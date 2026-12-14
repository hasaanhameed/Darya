"""Graph neural rain virtual gauges, trained by masking (in the spirit of IGNNK, Wu et al. 2021).

Each day is one graph: the stations reporting that day. During training, a random 25% of the visible
stations are masked (their rain and climatology are hidden) and the model learns to fill them in from
the rest. At test time, the hidden fold's stations are added as masked nodes. The loss is MSE on mm. No station identity is
learned, so the model works for stations it has never seen.

Models:
- gcn_gaussian: graph convolution with fixed Gaussian distance weights over the 10 nearest nodes
- graph_transformer_knn: attention over the 10 nearest nodes, with a learned distance/direction bias
- graph_transformer_full: attention over all nodes of the day, with the same learned bias

Run: python run_rain_gnn.py [model ...] [--seed N]
"""

import argparse
import time

import numpy as np
import torch
from torch import nn

from rain_data import N_FOLDS, load_rain_data, prediction_file, save_predictions, test_targets
from run_rain_classic import monthly_climatology, projected_km

torch.set_num_threads(12)
MASK_FRACTION = 0.25
K_NEAREST = 10
MAX_EPOCHS = 40
PATIENCE = 5
DAYS_PER_BATCH = 32
VAL_FROM = np.datetime64("2008-01-01")
N_NODE_IN = 9
N_EDGE_IN = 4


class DayGraphs:
    """Builds padded per-day tensors: node features, edge features, masks and targets."""

    def __init__(self, data, visible, clim):
        self.data = data
        self.visible = visible
        self.clim = clim
        xy = projected_km(data.lat, data.lon)
        self.xy = xy
        self.lat_s = (data.lat - 30) / 5
        self.lon_s = (data.lon - 70) / 5
        self.elev_s = data.elevation_m / 1000
        self.months = data.dates.month.to_numpy()
        self.doy = data.dates.dayofyear.to_numpy()

    def build(self, days, masks_for_day):
        """masks_for_day(day) -> (node station indices, is_masked bool array)."""
        graphs = [masks_for_day(d) for d in days]
        n_max = max(len(nodes) for nodes, _ in graphs)
        b = len(days)
        x = np.zeros((b, n_max, N_NODE_IN), np.float32)
        edge = np.zeros((b, n_max, n_max, N_EDGE_IN), np.float32)
        node_pad = np.ones((b, n_max), bool)
        knn = np.zeros((b, n_max, n_max), bool)
        target = np.full((b, n_max), np.nan, np.float32)
        masked = np.zeros((b, n_max), bool)
        for i, (day, (nodes, is_masked)) in enumerate(zip(days, graphs)):
            n = len(nodes)
            rain = self.data.rain[day, nodes]
            clim = self.clim[self.months[day] - 1, nodes]
            show_clim = ~is_masked & ~np.isnan(clim)
            x[i, :n] = np.column_stack([
                np.where(is_masked, 0, np.sqrt(np.clip(rain, 0, None))), ~is_masked,
                self.lat_s[nodes], self.lon_s[nodes], self.elev_s[nodes],
                np.full(n, np.sin(2 * np.pi * self.doy[day] / 365.25)),
                np.full(n, np.cos(2 * np.pi * self.doy[day] / 365.25)),
                np.where(show_clim, np.sqrt(np.nan_to_num(clim)), 0), show_clim])
            dist = self.data.distance_km[np.ix_(nodes, nodes)]
            d_xy = self.xy[nodes][None, :, :] - self.xy[nodes][:, None, :]
            d_elev = self.elev_s[nodes][None, :] - self.elev_s[nodes][:, None]
            edge[i, :n, :n] = np.stack([dist / 100, d_xy[..., 0] / 100, d_xy[..., 1] / 100, d_elev], axis=-1)
            nearest = np.argsort(dist, axis=1)[:, :K_NEAREST + 1]  # includes self
            knn[i, np.arange(n)[:, None], nearest] = True
            node_pad[i, :n] = False
            target[i, :n] = rain
            masked[i, :n] = is_masked
        return [torch.from_numpy(a) for a in (x, edge, node_pad, knn, target, masked)]


class GraphTransformerLayer(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.heads = heads
        self.norm1 = nn.LayerNorm(d)
        self.qkv = nn.Linear(d, 3 * d)
        self.out = nn.Linear(d, d)
        self.edge_bias = nn.Sequential(nn.Linear(N_EDGE_IN, 32), nn.GELU(), nn.Linear(32, heads))
        self.norm2 = nn.LayerNorm(d)
        self.ffn = nn.Sequential(nn.Linear(d, 2 * d), nn.GELU(), nn.Linear(2 * d, d))

    def forward(self, h, edge, allowed):
        b, n, d = h.shape
        q, k, v = self.qkv(self.norm1(h)).view(b, n, 3, self.heads, d // self.heads).permute(2, 0, 3, 1, 4)
        scores = q @ k.transpose(-1, -2) / (d // self.heads) ** 0.5 + self.edge_bias(edge).permute(0, 3, 1, 2)
        scores = scores.masked_fill(~allowed[:, None], float("-inf"))
        attn = torch.nan_to_num(scores.softmax(-1))
        h = h + self.out((attn @ v).transpose(1, 2).reshape(b, n, d))
        return h + self.ffn(self.norm2(h))


class GraphTransformer(nn.Module):
    def __init__(self, use_knn, d=96, layers=4, heads=4):
        super().__init__()
        self.use_knn = use_knn
        self.embed = nn.Sequential(nn.Linear(N_NODE_IN, d), nn.GELU(), nn.Linear(d, d))
        self.layers = nn.ModuleList([GraphTransformerLayer(d, heads) for _ in range(layers)])
        self.head = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, 1))

    def forward(self, x, edge, node_pad, knn):
        allowed = ~node_pad[:, None, :] & ~node_pad[:, :, None]
        if self.use_knn:
            allowed = allowed & knn
        h = self.embed(x)
        for layer in self.layers:
            h = layer(h, edge, allowed)
        return self.head(h).squeeze(-1)


class GaussianGCN(nn.Module):
    """h' = h + MLP([h, sum_j w_ij h_j]), w_ij = normalised exp(-d^2 / 2 sigma^2) over the 10 nearest."""

    def __init__(self, d=96, layers=4, sigma_km=100.0):
        super().__init__()
        self.sigma = sigma_km / 100
        self.embed = nn.Sequential(nn.Linear(N_NODE_IN, d), nn.GELU(), nn.Linear(d, d))
        self.updates = nn.ModuleList([nn.Sequential(nn.Linear(2 * d, d), nn.GELU(), nn.Linear(d, d))
                                      for _ in range(layers)])
        self.head = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, 1))

    def forward(self, x, edge, node_pad, knn):
        eye = torch.eye(x.shape[1], dtype=torch.bool)[None]
        weight = torch.exp(-edge[..., 0] ** 2 / (2 * self.sigma ** 2)) * (knn & ~eye & ~node_pad[:, None, :])
        weight = weight / weight.sum(-1, keepdim=True).clamp(min=1e-6)
        h = self.embed(x)
        for update in self.updates:
            h = h + update(torch.cat([h, weight @ h], dim=-1))
        return self.head(h).squeeze(-1)


MODELS = {
    "gcn_gaussian": lambda: GaussianGCN(),
    "graph_transformer_knn": lambda: GraphTransformer(use_knn=True),
    "graph_transformer_full": lambda: GraphTransformer(use_knn=False),
}


def run_fold(name, data, fold, seed):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    visible = data.visible_stations(fold)
    graphs = DayGraphs(data, visible, monthly_climatology(data, visible))
    reporting = ~np.isnan(data.rain) & visible[None, :]
    usable = reporting.sum(1) >= 5
    dates = data.dates.to_numpy()
    train_days = np.flatnonzero(data.is_train_day & usable & (dates < VAL_FROM))
    val_days = np.flatnonzero(data.is_train_day & usable & (dates >= VAL_FROM))
    if len(val_days) == 0:  # sparse networks may have no usable day after VAL_FROM: use the last 15% instead
        cut = int(0.85 * len(train_days))
        train_days, val_days = train_days[:cut], train_days[cut:]

    def random_mask(day, generator):
        nodes = np.flatnonzero(reporting[day])
        is_masked = generator.random(len(nodes)) < MASK_FRACTION
        if not is_masked.any():
            is_masked[generator.integers(len(nodes))] = True
        return nodes, is_masked

    val_rng = np.random.default_rng(1234)
    val_batches = [graphs.build(val_days[i:i + DAYS_PER_BATCH], lambda d: random_mask(d, val_rng))
                   for i in range(0, len(val_days), DAYS_PER_BATCH)]

    model = MODELS[name]()
    optimiser = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=1e-4)
    best, best_state, bad = np.inf, None, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        shuffled = rng.permutation(train_days)
        for i in range(0, len(shuffled), DAYS_PER_BATCH):
            batch_days = shuffled[i:i + DAYS_PER_BATCH]
            x, edge, pad, knn, target, masked = graphs.build(batch_days, lambda d: random_mask(d, rng))
            pred = model(x, edge, pad, knn)
            loss = ((pred - target.nan_to_num() / 10) ** 2)[masked].mean()  # MSE on mm / 10
            optimiser.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step()
        model.eval()
        with torch.no_grad():
            errors = [((model(x, e, p, k).clamp(min=0) * 10 - t) ** 2)[m] for x, e, p, k, t, m in val_batches]
        val_rmse = torch.cat(errors).mean().sqrt().item()
        if val_rmse < best:
            best, best_state, bad = val_rmse, {k: v.clone() for k, v in model.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    model.load_state_dict(best_state)

    test_days, test_stations = test_targets(data, fold)
    pred_out = np.zeros(len(test_days))
    unique_days = np.unique(test_days)

    def test_graph(day):
        targets = test_stations[test_days == day]
        nodes = np.concatenate([np.flatnonzero(reporting[day]), targets])
        return nodes, np.concatenate([np.zeros(reporting[day].sum(), bool), np.ones(len(targets), bool)])

    model.eval()
    with torch.no_grad():
        for i in range(0, len(unique_days), DAYS_PER_BATCH):
            batch_days = unique_days[i:i + DAYS_PER_BATCH]
            x, edge, pad, knn, _, masked = graphs.build(batch_days, test_graph)
            pred = (model(x, edge, pad, knn).clamp(min=0) * 10).numpy()
            for j, day in enumerate(batch_days):
                rows = np.flatnonzero(test_days == day)
                pred_out[rows] = pred[j][masked[j].numpy()]
    save_predictions(data, name if seed == 0 else f"{name}_seed{seed}", fold, test_days, test_stations, pred_out)
    return epoch + 1, best


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="*", default=list(MODELS))
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--variant", default="main")
    args = parser.parse_args()
    data = load_rain_data(args.variant)
    for name in args.models:
        start = time.time()
        run_name = name if args.seed == 0 else f"{name}_seed{args.seed}"
        for fold in range(N_FOLDS):
            if prediction_file(data, run_name, fold).exists():  # resume: this fold is already done
                continue
            epochs, val_rmse = run_fold(name, data, fold, args.seed)
            print(f"  {name} fold {fold}: {epochs} epochs, val rmse {val_rmse:.3f}", flush=True)
        print(f"{name}: {time.time() - start:.0f}s", flush=True)


if __name__ == "__main__":
    main()
