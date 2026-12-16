"""Trains the travel-time GNN leave-one-season-out and saves its forecasts and learned delays.

Run: python experiments/gnn_travel_time/run_gnn.py --seeds 0 1 2 3 4 [--glofas]
Writes to C:/Darya/data/derived/gnn_travel_time/ (not committed): one forecast CSV and one delay file per seed and fold.
"""

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from gnn_data import HISTORY_DAYS, MAX_LEAD, RiverData
from gnn_model import TravelTimeGNN

OUT_DIR = Path("C:/Darya/data/derived/gnn_travel_time")
LEARNING_RATE, WEIGHT_DECAY, BATCH, MAX_EPOCHS, PATIENCE = 1e-3, 1e-4, 64, 300, 30


def windows(data, seasons, mean, std):
    """Every issue day of the given seasons as model windows. Issue day j has data up to season day j-1."""
    values, observed, targets, keys = [], [], [], []
    for season in seasons:
        v, o, t = data.season_arrays(season, mean, std)
        n_days = len(data.season_days[season])
        for j in range(1, n_days):
            p = HISTORY_DAYS + j
            values.append(v[p - HISTORY_DAYS:p + MAX_LEAD])
            observed.append(o[p - HISTORY_DAYS:p + MAX_LEAD])
            targets.append(t[p:p + MAX_LEAD, :, :2])
            keys.append((season, j))
    return (torch.tensor(np.stack(values)), torch.tensor(np.stack(observed)), torch.tensor(np.stack(targets)), keys)


def masked_mse(pred, target):
    ok = ~torch.isnan(target)
    return ((pred[ok] - target[ok]) ** 2).mean()


def evaluate(model, values, observed, targets):
    model.eval()
    with torch.no_grad():
        preds = torch.cat([model(values[i:i + 256], observed[i:i + 256]) for i in range(0, len(values), 256)])
    return masked_mse(preds, targets).item(), preds


def train_fold(data, test_season, seed):
    seasons = data.seasons
    val_season = seasons[(seasons.index(test_season) + 1) % len(seasons)]
    train_seasons = [s for s in seasons if s not in (test_season, val_season)]
    mean, std, terciles = data.stats(train_seasons + [val_season])
    torch.manual_seed(seed)
    np.random.seed(seed)
    src, dst = data.edge_index()
    model = TravelTimeGNN(len(data.nodes), data.channels, data.structure, src, dst, terciles, data.depth)
    optimiser = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    train = windows(data, train_seasons, mean, std)
    val = windows(data, [val_season], mean, std)
    test = windows(data, [test_season], mean, std)
    best, best_state, since_best, epoch = np.inf, None, 0, 0
    generator = torch.Generator().manual_seed(seed)
    for epoch in range(MAX_EPOCHS):
        model.train()
        order = torch.randperm(len(train[0]), generator=generator)
        for i in range(0, len(order), BATCH):
            idx = order[i:i + BATCH]
            loss = masked_mse(model(train[0][idx], train[1][idx]), train[2][idx])
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()
        val_loss, _ = evaluate(model, *val[:3])
        if val_loss < best - 1e-5:
            best, best_state, since_best = val_loss, {k: v.clone() for k, v in model.state_dict().items()}, 0
        else:
            since_best += 1
            if since_best >= PATIENCE:
                break
    model.load_state_dict(best_state)
    _, preds = evaluate(model, *test[:3])
    days = data.season_days[test_season]
    rows = []
    inflow = preds[..., 0].numpy() * std[:, 0] + mean[:, 0]  # [issue days, leads, nodes], log1p cfs
    for i, (_, j) in enumerate(test[3]):
        for k in range(MAX_LEAD):
            target_index = j + k
            if target_index >= len(days):
                continue
            for n, node in enumerate(data.nodes):
                rows.append((days[target_index], node, k + 1, float(np.expm1(inflow[i, k, n]))))
    forecasts = pd.DataFrame(rows, columns=["day", "node", "lead", "gnn_cfs"])
    forecasts["season"], forecasts["seed"] = test_season, seed
    delays = model.delay_weights().detach().numpy()  # [edges, terciles, lags]
    return forecasts, delays, {"season": test_season, "seed": seed, "val_season": val_season,
                               "epochs": epoch + 1, "best_val_mse": best}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    parser.add_argument("--glofas", action="store_true")
    parser.add_argument("--seasons", type=int, nargs="*", help="test seasons (default: all)")
    args = parser.parse_args()
    torch.set_num_threads(2)
    data = RiverData(with_glofas=args.glofas)
    variant = "gnn_glofas" if args.glofas else "gnn"
    out = OUT_DIR / variant
    out.mkdir(parents=True, exist_ok=True)
    for seed in args.seeds:
        for season in args.seasons or data.seasons:
            start = time.time()
            forecasts, delays, log = train_fold(data, season, seed)
            forecasts.to_csv(out / f"forecasts_seed{seed}_{season}.csv", index=False)
            np.save(out / f"delays_seed{seed}_{season}.npy", delays)
            log["seconds"] = round(time.time() - start)
            pd.DataFrame([log]).to_csv(out / f"log_seed{seed}_{season}.csv", index=False)
            print(variant, log, flush=True)


if __name__ == "__main__":
    main()
