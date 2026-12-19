"""Deep-learning rain virtual gauges on per-sample features (PyTorch, CPU).

Models:
- mlp: flat features -> 3-layer MLP
- deepsets: each neighbour encoded alone, mean-pooled, joined with context
- neighbour_attention: a transformer over [target query token + K neighbour tokens] ("learned kriging")
- neighbour_attention_hurdle: same encoder, but outputs P(wet) and a log-normal amount
- ft_transformer: every flat feature becomes a token, then a transformer (Gorishniy et al. 2021)

Targets are sqrt(mm) with MSE (plus a variance correction when decoding), or mm with MSE for the
*_mm models, or the hurdle likelihood. Early stopping uses 15% of the training
stations, held out by station so validation also measures unseen-station skill.

Run: python run_rain_dl.py [model ...] [--seed N]
"""

import argparse
import time

import numpy as np
import torch
from torch import nn

from rain_data import N_FOLDS, load_rain_data, prediction_file, save_predictions
from rain_features import CONTEXT_FIELDS, NEIGH_FIELDS, fold_samples

torch.set_num_threads(12)
MAX_EPOCHS = 12
PATIENCE = 3
SAMPLES_PER_EPOCH = 120_000  # each epoch is a fresh random draw, to keep CPU training time sane
BATCH = 1024
WET_MM = 0.1


# ---------- input scaling (one place) ----------

def scale_neighbours(neigh):
    """value and clim -> sqrt(mm); distances and offsets -> /100 km; elevation -> /1000 m. Adds a 'present' flag."""
    present = ~np.isnan(neigh[..., 0:1])
    out = np.nan_to_num(neigh.copy())
    out[..., 0] = np.sqrt(np.clip(out[..., 0], 0, None))
    out[..., 5] = np.sqrt(np.clip(out[..., 5], 0, None))
    out[..., 1:4] /= 100.0
    out[..., 4] /= 1000.0
    return np.concatenate([out, present], axis=-1).astype(np.float32)


class ContextScaler:
    def fit(self, context):
        self.mean = np.nanmean(context, axis=0)
        std = np.nanstd(context, axis=0)
        # a field that never varies in training (e.g. no gauge within 100 km on a thinned network) carries no
        # information; dividing by ~0 would blow up any test row where it differs, so leave it unscaled
        self.std = np.where(std < 1e-3, 1.0, std)
        return self

    def transform(self, context):
        missing = np.isnan(context)
        scaled = np.nan_to_num((context - self.mean) / self.std)
        flags = missing[:, [CONTEXT_FIELDS.index("interp_clim_mm"), CONTEXT_FIELDS.index("idw_p2_yesterday")]]
        return np.concatenate([scaled, flags], axis=1).astype(np.float32)


# ---------- models ----------

N_NEIGH_IN = len(NEIGH_FIELDS) + 1
N_CONTEXT_IN = len(CONTEXT_FIELDS) + 2


class MLP(nn.Module):
    def __init__(self, n_in, hidden=256):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, hidden), nn.GELU(), nn.Dropout(0.1),
                                 nn.Linear(hidden, hidden), nn.GELU(), nn.Dropout(0.1),
                                 nn.Linear(hidden, 128), nn.GELU(), nn.Linear(128, 1))

    def forward(self, neigh, context):
        return self.net(torch.cat([context, neigh.flatten(1)], dim=1)).squeeze(-1)


class DeepSets(nn.Module):
    def __init__(self, d=128):
        super().__init__()
        self.phi = nn.Sequential(nn.Linear(N_NEIGH_IN, d), nn.GELU(), nn.Linear(d, d), nn.GELU())
        self.rho = nn.Sequential(nn.Linear(d + N_CONTEXT_IN, 256), nn.GELU(), nn.Dropout(0.1),
                                 nn.Linear(256, 128), nn.GELU(), nn.Linear(128, 1))

    def forward(self, neigh, context):
        present = neigh[..., -1:]
        pooled = (self.phi(neigh) * present).sum(1) / present.sum(1).clamp(min=1)
        return self.rho(torch.cat([pooled, context], dim=1)).squeeze(-1)


class NeighbourAttention(nn.Module):
    """The target is a query token built from context; neighbours are tokens built from their features."""

    def __init__(self, d=96, layers=3, heads=4, n_out=1):
        super().__init__()
        self.neigh_in = nn.Sequential(nn.Linear(N_NEIGH_IN, d), nn.GELU(), nn.Linear(d, d))
        self.query_in = nn.Sequential(nn.Linear(N_CONTEXT_IN, d), nn.GELU(), nn.Linear(d, d))
        layer = nn.TransformerEncoderLayer(d, heads, dim_feedforward=2 * d, dropout=0.1, batch_first=True,
                                           norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, layers)
        self.head = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, d), nn.GELU(), nn.Linear(d, n_out))

    def forward(self, neigh, context):
        tokens = torch.cat([self.query_in(context)[:, None], self.neigh_in(neigh)], dim=1)
        pad = torch.cat([torch.zeros_like(neigh[:, :1, -1]), 1 - neigh[..., -1]], dim=1).bool()
        out = self.head(self.encoder(tokens, src_key_padding_mask=pad)[:, 0])
        return out.squeeze(-1) if out.shape[-1] == 1 else out


class FTTransformer(nn.Module):
    def __init__(self, n_features, d=32, layers=3, heads=4):
        super().__init__()
        self.weight = nn.Parameter(torch.randn(n_features, d) * 0.1)
        self.bias = nn.Parameter(torch.zeros(n_features, d))
        self.cls = nn.Parameter(torch.zeros(1, 1, d))
        layer = nn.TransformerEncoderLayer(d, heads, dim_feedforward=2 * d, dropout=0.1, batch_first=True,
                                           norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, layers)
        self.head = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, 1))

    def forward(self, neigh, context):
        x = torch.cat([context, neigh.flatten(1)], dim=1)
        tokens = x[..., None] * self.weight + self.bias
        tokens = torch.cat([self.cls.expand(len(x), -1, -1), tokens], dim=1)
        return self.head(self.encoder(tokens)[:, 0]).squeeze(-1)


# ---------- losses and decoding ----------

def sqrt_mse(output, y_mm):
    return nn.functional.mse_loss(output, torch.sqrt(y_mm))


def decode_sqrt(output):
    return output.clamp(min=0) ** 2


def mm_mse(output, y_mm):
    """MSE directly on mm (scaled by 1/10): the loss that matches the RMSE we score on."""
    return nn.functional.mse_loss(output, y_mm / 10)


def decode_mm(output):
    return output.clamp(min=0) * 10


def hurdle_loss(output, y_mm):
    """output[:, 0] = logit P(wet); output[:, 1:3] = mean and log-sd of log1p(amount) on wet days."""
    wet = (y_mm >= WET_MM).float()
    occurrence = nn.functional.binary_cross_entropy_with_logits(output[:, 0], wet)
    mu, log_sd = output[:, 1], output[:, 2].clamp(-3, 2)
    z = (torch.log1p(y_mm) - mu) / log_sd.exp()
    amount_nll = ((0.5 * z ** 2 + log_sd) * wet).sum() / wet.sum().clamp(min=1)
    return occurrence + amount_nll


def decode_hurdle(output):
    p_wet = torch.sigmoid(output[:, 0])
    sd = output[:, 2].clamp(-3, 2).exp()
    return p_wet * (torch.exp(output[:, 1] + sd ** 2 / 2) - 1).clamp(min=0)


MODELS = {
    "mlp": (lambda: MLP(N_CONTEXT_IN + 10 * N_NEIGH_IN), sqrt_mse, decode_sqrt),
    "deepsets": (DeepSets, sqrt_mse, decode_sqrt),
    "neighbour_attention": (NeighbourAttention, sqrt_mse, decode_sqrt),
    "neighbour_attention_hurdle": (lambda: NeighbourAttention(n_out=3), hurdle_loss, decode_hurdle),
    "ft_transformer": (lambda: FTTransformer(N_CONTEXT_IN + 10 * N_NEIGH_IN), sqrt_mse, decode_sqrt),
    # same networks, trained on mm instead of sqrt(mm)
    "mlp_mm": (lambda: MLP(N_CONTEXT_IN + 10 * N_NEIGH_IN), mm_mse, decode_mm),
    "deepsets_mm": (DeepSets, mm_mse, decode_mm),
    "neighbour_attention_mm": (NeighbourAttention, mm_mse, decode_mm),
    "ft_transformer_mm": (lambda: FTTransformer(N_CONTEXT_IN + 10 * N_NEIGH_IN), mm_mse, decode_mm),
}


# ---------- training ----------

def predict(model, decode, neigh, context):
    model.eval()
    outs = []
    with torch.no_grad():
        for i in range(0, len(neigh), 8192):
            outs.append(decode(model(torch.from_numpy(neigh[i:i + 8192]), torch.from_numpy(context[i:i + 8192]))))
    return torch.cat(outs).numpy()


def train_and_predict(name, train, test, seed):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    build, loss_fn, decode = MODELS[name]

    stations = np.unique(train.stations)
    val_stations = rng.choice(stations, size=max(1, int(0.15 * len(stations))), replace=False)
    is_val = np.isin(train.stations, val_stations)
    scaler = ContextScaler().fit(train.context[~is_val])
    tr_n, tr_c, tr_y = scale_neighbours(train.neigh[~is_val]), scaler.transform(train.context[~is_val]), train.y_mm[~is_val]
    va_n, va_c, va_y = scale_neighbours(train.neigh[is_val]), scaler.transform(train.context[is_val]), train.y_mm[is_val]
    te_n, te_c = scale_neighbours(test.neigh), scaler.transform(test.context)

    model = build()
    optimiser = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimiser, T_max=MAX_EPOCHS)
    best_rmse, best_state, bad_epochs = np.inf, None, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        order = rng.permutation(len(tr_y))[:SAMPLES_PER_EPOCH]
        for i in range(0, len(order), BATCH):
            b = order[i:i + BATCH]
            loss = loss_fn(model(torch.from_numpy(tr_n[b]), torch.from_numpy(tr_c[b])), torch.from_numpy(tr_y[b]))
            optimiser.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step()
        scheduler.step()
        val_rmse = np.sqrt(np.mean((predict(model, decode, va_n, va_c) - va_y) ** 2))
        if val_rmse < best_rmse:
            best_rmse, best_state, bad_epochs = val_rmse, {k: v.clone() for k, v in model.state_dict().items()}, 0
        else:
            bad_epochs += 1
            if bad_epochs >= PATIENCE:
                break
    model.load_state_dict(best_state)
    test_pred = predict(model, decode, te_n, te_c)
    if loss_fn is sqrt_mse:  # squaring a mean of sqrt values is biased low: add the held-out residual variance
        val_sqrt = np.sqrt(predict(model, decode, va_n, va_c))
        test_pred = test_pred + np.mean((val_sqrt - np.sqrt(va_y)) ** 2)
    return test_pred, epoch + 1, best_rmse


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
            train, test = fold_samples(data, fold)
            pred, epochs, val_rmse = train_and_predict(name, train, test, args.seed)
            save_predictions(data, run_name, fold, test.days, test.stations, pred)
            print(f"  {run_name} fold {fold}: {epochs} epochs, val rmse {val_rmse:.3f}", flush=True)
        print(f"{run_name}: {time.time() - start:.0f}s", flush=True)


if __name__ == "__main__":
    main()
