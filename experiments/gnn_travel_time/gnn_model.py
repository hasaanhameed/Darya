"""Directed message-passing model with a learned, flow-dependent delay on every river edge.

One call steps the river forward one day at a time for MAX_LEAD days. Within a day, nodes are resolved
upstream to downstream (repeated passes over the graph), so a same-day upstream value is always the
model's own forecast inside the forecast window, never an observation.
"""

import torch
from torch import nn

from gnn_data import HISTORY_DAYS, MAX_LEAD

OWN_LAGS = 10
MAX_DELAY = 5
HIDDEN = 32
DROPOUT = 0.2
NODE_EMBEDDING = 4


class TravelTimeGNN(nn.Module):
    def __init__(self, n_nodes, channels, structure, edge_src, edge_dst, terciles, depth):
        super().__init__()
        self.n_nodes, self.channels, self.depth = n_nodes, channels, depth
        self.register_buffer("structure", torch.as_tensor(structure))
        self.register_buffer("src", torch.as_tensor(edge_src, dtype=torch.long))
        self.register_buffer("dst", torch.as_tensor(edge_dst, dtype=torch.long))
        self.register_buffer("terciles", torch.as_tensor(terciles, dtype=torch.float32))
        n_edges = len(edge_src)
        self.register_buffer("from_upstream", torch.eye(n_nodes)[self.src])  # [E, N]: picks each edge's upstream node
        index = torch.tensor([[MAX_DELAY + i - d for d in range(MAX_DELAY + 1)] for i in range(MAX_DELAY + 1)])
        self.register_buffer("past_index", index.clamp(max=2 * MAX_DELAY - 1))  # [6 days, 6 lags] into days p-10..p-1
        self.register_buffer("past_valid", (index <= 2 * MAX_DELAY - 1).float()[None, :, :, None, None])
        self.register_buffer("to_downstream", torch.eye(n_nodes)[self.dst].T.contiguous())  # [N, E]: sums into node
        self.node_embedding = nn.Parameter(torch.zeros(n_nodes, NODE_EMBEDDING))
        own_inputs = OWN_LAGS * channels * 2 + structure.shape[1] + NODE_EMBEDDING
        self.own_encoder = nn.Sequential(nn.Linear(own_inputs, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, HIDDEN))
        self.upstream_embed = nn.Linear(channels * 2, HIDDEN)
        self.message1 = nn.Linear(HIDDEN, HIDDEN)
        self.self2 = nn.Linear(HIDDEN, HIDDEN)
        self.message2 = nn.Linear(HIDDEN, HIDDEN)
        self.head = nn.Linear(HIDDEN, 2)  # change in inflow and release
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)
        self.delay_logits = nn.Parameter(torch.zeros(n_edges, 3, MAX_DELAY + 1))  # per edge, per upstream tercile
        self.dropout = nn.Dropout(DROPOUT)

    def delay_weights(self):
        """Soft delay over lags 0..MAX_DELAY days, shape [edges, terciles, lags]."""
        return torch.softmax(self.delay_logits, dim=-1)

    def _aggregate(self, per_edge):
        """Sum edge messages [B, ..., E, H] into their downstream node -> [B, ..., N, H]."""
        return torch.matmul(self.to_downstream, per_edge)

    def _upstream_of(self, per_node):
        """Each edge's upstream node value: [B, ..., N, H] -> [B, ..., E, H]."""
        return torch.matmul(self.from_upstream, per_node)

    def _edge_delays(self, values, p):
        """Delay weights for days p-5..p, picked by the upstream node's release tercile on the day before."""
        release_prev = values[:, p - MAX_DELAY - 1:p, :, 1][:, :, self.src]  # [B, 6, E]
        cuts = self.terciles[self.src]  # [E, 2]
        tercile = (release_prev > cuts[:, 0]).long() + (release_prev > cuts[:, 1]).long()
        return self.delay_weights()[torch.arange(len(self.src), device=values.device), tercile]  # [B, 6, E, 6]

    def _prepare_day(self, values, observed, p):
        """Everything for day p that does not depend on day p's own values (fixed during the passes)."""
        batch, n_days = values.shape[0], MAX_DELAY + 1  # layer-1 days p-5..p, needed by layer 2
        both = torch.cat([values, observed], dim=-1)
        lags = both[:, p - MAX_DELAY - OWN_LAGS:p].unfold(1, OWN_LAGS, 1)[:, :n_days]  # [B, 6, N, 2C, L]
        lags = lags.reshape(batch, n_days, self.n_nodes, -1)
        static = torch.cat([self.structure, self.node_embedding], dim=-1).expand(batch, n_days, -1, -1)
        own = self.own_encoder(torch.cat([lags, static], dim=-1))  # [B, 6, N, H]
        weights = self._edge_delays(values, p)  # [B, 6, E, D]
        upstream = self._upstream_of(self.upstream_embed(both[:, p - 2 * MAX_DELAY:p]))  # days p-10..p-1, [B, 10, E, H]
        # layer-1 message from days strictly before p: day q = p-5+i at lag d reads day p-5+i-d (index 5+i-d)
        shifted = upstream[:, self.past_index]  # [B, 6, D, E, H]
        past = (weights.permute(0, 1, 3, 2).unsqueeze(-1) * self.past_valid * shifted).sum(dim=2)  # [B, 6, E, H]
        h1_before = self.dropout(torch.relu(own[:, :-1] + self.message1(self._aggregate(past[:, :-1]))))
        return own[:, -1], weights, past[:, -1], h1_before

    def _predict_day(self, values, observed, p, prepared, guess):
        """Forecast day p for every node, using the current guess of day p's upstream values [B, N, C]."""
        own_p, weights, past_p, h1_before = prepared
        today = self.upstream_embed(torch.cat([guess, observed[:, p]], dim=-1))
        today = self._upstream_of(today)  # [B, E, H]
        message1 = past_p + weights[:, -1, :, 0:1] * today
        h1_p = self.dropout(torch.relu(own_p + self.message1(self._aggregate(message1))))
        h1 = torch.cat([h1_before, h1_p.unsqueeze(1)], dim=1)  # days p-5..p
        h1_up = self._upstream_of(h1.flip(1))  # [B, D, E, H], lag d = day p-d
        message2 = (weights[:, -1].permute(0, 2, 1).unsqueeze(-1) * h1_up).sum(dim=1)
        h2 = self.dropout(torch.relu(self.self2(h1_p) + self.message2(self._aggregate(message2))))
        return values[:, p - 1, :, :2] + self.head(h2)  # [B, N, 2]

    def forward(self, values, observed):
        """values, observed: [B, HISTORY_DAYS + MAX_LEAD, N, C]; the last MAX_LEAD days are unknown.

        Returns forecasts of inflow and release for those days, [B, MAX_LEAD, N, 2].
        """
        values, observed = values.clone(), observed.clone()
        values[:, HISTORY_DAYS:] = values[:, HISTORY_DAYS - 1:HISTORY_DAYS]  # nothing about the future is visible
        observed[:, HISTORY_DAYS:] = 0.0
        forecasts = []
        for step in range(MAX_LEAD):
            p = HISTORY_DAYS + step
            observed[:, p, :, :2] = 1.0  # day p will hold the model's own forecast
            prepared = self._prepare_day(values, observed, p)
            guess = values[:, p]
            for _ in range(self.depth + 1):  # each pass settles one more level of the river, upstream first
                today = self._predict_day(values, observed, p, prepared, guess)
                guess = torch.cat([today, values[:, p, :, 2:]], dim=-1)
            values = torch.cat([values[:, :p], guess.unsqueeze(1), values[:, p + 1:]], dim=1)
            forecasts.append(today)
        return torch.stack(forecasts, dim=1)
