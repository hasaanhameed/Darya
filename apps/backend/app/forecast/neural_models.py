"""The neural forecasting model of E2-E9, written in plain PyTorch (ADR-037).

One shared GRU encodes each node's recent history (all nodes at once). Optionally the nodes then pass
messages along the river graph, and one small head per target series predicts the change in log flow
from the last known value for leads 1, 2 and 3 together (a direct multi-horizon head).

Graph choices (`NetConfig.graph`), the arms of experiment E3:
    none      isolated nodes; a node sees only its own history
    concat    E2(a): the hidden states of a node's upstream nodes are concatenated into its head, no message passing
    directed  one-hop upstream-to-downstream messages, repeated `depth` times
    reach     every node hears from all its upstream nodes, weighted by 1/(hops)
    reversed  the directed graph with every edge flipped (negative control)
    random    the directed graph with edges randomly rewired, same in-degree (negative control)
    learned   a learned adjacency, softmax(relu(E1 E2^T)) as in Graph WaveNet
"""

from dataclasses import dataclass, field, replace

import numpy as np
import torch
from torch import nn

from app.forecast.reference_tables import read_node_types, read_river_edges
from app.forecast.sequence_data import FLOW_CHANNELS, NODE_IDS
from app.forecast.targets import TARGETS, ancestors

MAX_ANCESTORS = 6
SKIP_DAYS = 3
SKIP_NODES = 5
STRUCTURES = ["dam", "barrage", "headworks", "gauge"]


@dataclass(frozen=True)
class NetConfig:
    hidden: int = 32
    graph: str = "none"
    depth: int = 1
    hide_probability: float = 0.5        # share of past flow and level values hidden while training (Nearing 2022)
    drop_channels: tuple = ()            # channel names whose inputs are removed (E4 rain, GloFAS and satellite ablations)
    use_flow_channels: bool = True       # False: no node's flow or level is given (E2 "autoregressive off")
    messages_from_flows: bool = True     # False: neighbours send messages built without their flow channels (E3 arm B)
    window_days: int = 30
    epochs: int = 30
    learning_rate: float = 2e-3
    weight_decay: float = 1e-4
    batch_size: int = 64
    dropout: float = 0.1
    rewire_seed: int = 0
    skip_upstream: bool = True           # the linear path also reads the measured upstream nodes (False: own node only)
    use_ridge_offset: bool = False       # the network learns a correction to the E1 ridge forecast
    linear_skip: bool = False            # add a linear path from the last 3 days of own and upstream flows to each head
    node_dropout_probability: float = 0.0   # E5: chance that a whole node's observations are hidden for a sample
    extra: tuple = field(default_factory=tuple)   # free-form labels carried into results


def adjacency_matrix(kind: str, rewire_seed: int = 0) -> np.ndarray:
    """A[n, m] is the weight of the message from node m to node n. Rows are normalised to sum to 1."""
    edges = read_river_edges()
    index = {node: number for number, node in enumerate(NODE_IDS)}
    pairs = [(index[u], index[d]) for u, d in edges[["upstream_node_id", "downstream_node_id"]].itertuples(index=False)]
    matrix = np.zeros((len(NODE_IDS), len(NODE_IDS)), dtype=np.float32)
    if kind in ("directed", "learned_start"):
        for upstream, downstream in pairs:
            matrix[downstream, upstream] = 1
    elif kind == "reversed":
        for upstream, downstream in pairs:
            matrix[upstream, downstream] = 1
    elif kind == "reach":
        for node in NODE_IDS:
            for parent, hops in upstream_hops(node, edges).items():
                matrix[index[node], index[parent]] = 1 / hops
    elif kind == "random":
        generator = np.random.default_rng(rewire_seed)
        for downstream in {d for _, d in pairs}:
            count = sum(1 for _, d in pairs if d == downstream)
            choices = [n for n in range(len(NODE_IDS)) if n != downstream]
            for upstream in generator.choice(choices, size=count, replace=False):
                matrix[downstream, upstream] = 1
    else:
        raise ValueError(f"Unknown graph {kind}")
    row_sums = matrix.sum(axis=1, keepdims=True)
    return np.divide(matrix, row_sums, out=np.zeros_like(matrix), where=row_sums > 0)


def upstream_hops(node_id: str, edges) -> dict[str, int]:
    """Every node upstream of `node_id` with its distance in edges."""
    parents = edges.groupby("downstream_node_id")["upstream_node_id"].apply(list).to_dict()
    distance, frontier = {}, [node_id]
    for hops in range(1, len(NODE_IDS)):
        frontier = [p for n in frontier for p in parents.get(n, []) if p not in distance and p != node_id]
        for parent in frontier:
            distance[parent] = hops
        if not frontier:
            break
    return distance


def ancestor_index_matrix() -> np.ndarray:
    """[N, MAX_ANCESTORS] node numbers of each node's upstream nodes, padded with N (a zero vector)."""
    index = {node: number for number, node in enumerate(NODE_IDS)}
    matrix = np.full((len(NODE_IDS), MAX_ANCESTORS), len(NODE_IDS), dtype=np.int64)
    for node in NODE_IDS:
        for slot, parent in enumerate(ancestors(node)[:MAX_ANCESTORS]):
            matrix[index[node], slot] = index[parent]
    return matrix


def static_node_features() -> np.ndarray:
    """One row per node: structure type one-hot and whether it has a measured flow."""
    types = read_node_types().set_index("node_id").loc[NODE_IDS]
    structure = np.stack([(types["structure"] == name).to_numpy() for name in STRUCTURES], axis=1)
    measured = types["measured_flow_source"].notna().to_numpy()[:, None]
    return np.hstack([structure, measured]).astype(np.float32)


class ForecastNet(nn.Module):
    def __init__(self, config: NetConfig, channels: list[str]):
        super().__init__()
        self.config = config
        self.channels = channels
        self.flow_columns = [i for i, name in enumerate(channels) if name in FLOW_CHANNELS]
        n_nodes, hidden = len(NODE_IDS), config.hidden
        self.register_buffer("static", torch.tensor(static_node_features()))
        self.node_embedding = nn.Embedding(n_nodes, 4)
        input_size = 2 * len(channels) + 2 + self.static.shape[1] + 4
        self.encoder = nn.GRU(input_size, hidden, batch_first=True)
        self.dropout = nn.Dropout(config.dropout)
        self.target_nodes = [NODE_IDS.index(target.node_id) for target in TARGETS]
        if config.graph in ("directed", "reach", "reversed", "random"):
            self.register_buffer("adjacency", torch.tensor(adjacency_matrix(config.graph, config.rewire_seed)))
        elif config.graph == "learned":
            self.source_embedding = nn.Parameter(torch.randn(n_nodes, 8) * 0.3)
            self.sink_embedding = nn.Parameter(torch.randn(n_nodes, 8) * 0.3)
        if config.graph != "none" and config.graph != "concat":
            self.message_layers = nn.ModuleList([nn.Linear(2 * hidden, hidden) for _ in range(config.depth)])
            self.norms = nn.ModuleList([nn.LayerNorm(hidden) for _ in range(config.depth)])
        if config.graph == "concat":
            self.register_buffer("ancestor_index", torch.tensor(ancestor_index_matrix()))
        if config.linear_skip:
            from app.forecast.targets import measured_ancestors
            slots = np.full((len(TARGETS), SKIP_NODES), len(NODE_IDS), dtype=np.int64)
            for number, target in enumerate(TARGETS):
                nodes = [target.node_id, *(measured_ancestors(target.node_id) if config.skip_upstream else [])][:SKIP_NODES]
                slots[number, :len(nodes)] = [NODE_IDS.index(node) for node in nodes]
            self.register_buffer("skip_nodes", torch.tensor(slots))
            self.skip_layers = nn.ModuleList([nn.Linear(2 * SKIP_DAYS * SKIP_NODES * len(self.flow_columns), 3)
                                              for _ in TARGETS])
        head_input = hidden * (1 + MAX_ANCESTORS) if config.graph == "concat" else hidden
        self.heads = nn.ModuleList([nn.Sequential(nn.Linear(head_input, hidden), nn.ReLU(), nn.Linear(hidden, 3))
                                    for _ in TARGETS])
        if config.use_ridge_offset:  # start from the ridge forecast: the network begins as "no correction"
            for head in self.heads:
                nn.init.zeros_(head[-1].weight)
                nn.init.zeros_(head[-1].bias)

    def encode(self, values, known, seasonal) -> torch.Tensor:
        """[B, W, N, C] -> hidden state [B, N, H] of each node."""
        batch, window, nodes, _ = values.shape
        node_part = torch.cat([self.static, self.node_embedding.weight], dim=1)
        node_part = node_part[None, None].expand(batch, window, nodes, -1)
        seasonal = seasonal[:, None, None, :].expand(batch, window, nodes, -1)
        inputs = torch.cat([values, known, seasonal, node_part], dim=-1)
        inputs = inputs.permute(0, 2, 1, 3).reshape(batch * nodes, window, -1)
        _, last = self.encoder(inputs)
        return self.dropout(last[0].reshape(batch, nodes, -1))

    def learned_adjacency(self) -> torch.Tensor:
        return torch.softmax(torch.relu(self.sink_embedding @ self.source_embedding.T), dim=1)

    def forward(self, values, known, seasonal) -> torch.Tensor:
        """Predicted standardised log changes [B, S, 3]."""
        hidden = self.encode(values, known, seasonal)
        message_source = hidden
        if self.config.graph != "none" and not self.config.messages_from_flows and self.flow_columns:
            no_flow_known = known.clone()
            no_flow_known[..., self.flow_columns] = 0
            message_source = self.encode(values * no_flow_known, no_flow_known, seasonal)
        if self.config.graph == "concat":
            padded = torch.cat([message_source, torch.zeros_like(message_source[:, :1])], dim=1)
            neighbours = padded[:, self.ancestor_index]                      # [B, N, K, H]
            hidden = torch.cat([hidden, neighbours.flatten(2)], dim=2)
        elif self.config.graph not in ("none",):
            adjacency = self.learned_adjacency() if self.config.graph == "learned" else self.adjacency
            for layer, norm in zip(self.message_layers, self.norms):
                messages = torch.einsum("nm,bmh->bnh", adjacency, message_source if layer is self.message_layers[0] else hidden)
                hidden = norm(hidden + torch.relu(layer(torch.cat([hidden, messages], dim=-1))))
        outputs = [head(hidden[:, node] if self.config.graph != "concat" else hidden[:, node])
                   for head, node in zip(self.heads, self.target_nodes)]
        outputs = torch.stack(outputs, dim=1)
        if self.config.linear_skip:
            outputs = outputs + self.skip_output(values, known)
        return outputs

    def skip_output(self, values, known) -> torch.Tensor:
        """Linear forecast from the last 3 days of flow and level at the series' node and its measured upstream nodes."""
        recent = torch.cat([values[:, -SKIP_DAYS:, :, self.flow_columns], known[:, -SKIP_DAYS:, :, self.flow_columns]], dim=-1)
        padded = torch.cat([recent, torch.zeros_like(recent[:, :, :1])], dim=2)            # [B, D, N+1, F]
        outputs = []
        for number, layer in enumerate(self.skip_layers):
            picked = padded[:, :, self.skip_nodes[number]]                                  # [B, D, K, F]
            outputs.append(layer(picked.flatten(1)))
        return torch.stack(outputs, dim=1)


def with_config(config: NetConfig, **changes) -> NetConfig:
    return replace(config, **changes)
