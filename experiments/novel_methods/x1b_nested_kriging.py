"""X1b: ordinary kriging with a two-scale (nested) correlogram.

X1 showed that a single exponential correlogram misfits daily rain near zero distance: gauges under 5 km apart
correlate at 0.92, but the fitted single exponential says 0.66. Rain has a short convective scale and a long
synoptic scale. Here the correlogram is
    rho(d) = c_short * exp(-d / L_short) + c_long * exp(-d / L_long),   nugget = 1 - c_short - c_long
fitted per calendar month on visible gauges only.

Uses the `allyears` variant (visible gauges' 2010-2015 days may be used for fitting), because most close gauge
pairs only start in 2012. Hidden gauges are never used. Compare with `kriging_ok@allyears`.

Run from this folder: python x1b_nested_kriging.py [variant]   (default allyears; also main, thin50, block, ...)
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import N_FOLDS, load_rain_data, save_predictions, test_targets  # noqa: E402
from run_rain_classic import nearest_visible, projected_km  # noqa: E402

MODEL_NAME = "kriging_nested"
K_NEIGHBOURS = 15
RESULTS = Path(__file__).parent / "results" / "x1"


def nested(d, c_short, l_short, c_long, l_long):
    return c_short * np.exp(-d / l_short) + c_long * np.exp(-d / l_long)


def fit_monthly_nested(data, visible):
    months = data.dates.month.to_numpy()
    idx = np.flatnonzero(visible)
    dist = data.distance_km[np.ix_(idx, idx)]
    upper = np.triu_indices(len(idx), k=1)
    params = {}
    for m in range(1, 13):
        block = pd.DataFrame(data.rain[np.ix_(data.is_train_day & (months == m), idx)])
        corr = block.corr(min_periods=200).to_numpy()[upper]
        d = dist[upper]
        ok = ~np.isnan(corr)
        p, _ = curve_fit(nested, d[ok], corr[ok], p0=[0.3, 10, 0.5, 300],
                         bounds=([0, 1, 0, 50], [1, 50, 1, 5000]))
        if p[0] + p[2] > 0.999:  # keep a positive nugget so the kriging system stays well conditioned
            p[0], p[2] = p[0] * 0.999 / (p[0] + p[2]), p[2] * 0.999 / (p[0] + p[2])
        params[m] = tuple(p)
    return params


def kriging(xy_neigh, values, xy_target, p):
    n, k, _ = xy_neigh.shape
    d_nn = np.linalg.norm(xy_neigh[:, :, None, :] - xy_neigh[:, None, :, :], axis=-1)
    d_nt = np.linalg.norm(xy_neigh - xy_target[:, None, :], axis=-1)
    cov_nn = nested(d_nn, *p) + (1 - p[0] - p[2]) * np.eye(k)[None]
    cov_nt = nested(d_nt, *p)
    system = np.zeros((n, k + 1, k + 1))
    system[:, :k, :k] = cov_nn
    system[:, :k, k] = 1
    system[:, k, :k] = 1
    rhs = np.concatenate([cov_nt, np.ones((n, 1))], axis=1)
    weights = np.linalg.solve(system, rhs[..., None])[:, :k, 0]
    return (weights * values).sum(axis=1)


def run_fold(data, fold):
    visible = data.visible_stations(fold)
    days, stations = test_targets(data, fold)
    params = fit_monthly_nested(data, visible)
    xy = projected_km(data.lat, data.lon)
    months = data.dates.month.to_numpy()
    pred = np.zeros(len(days))
    for day in np.unique(days):
        rows = np.flatnonzero(days == day)
        targets = stations[rows]
        avail_idx = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        dist = data.distance_km[np.ix_(targets, avail_idx)]
        order, _ = nearest_visible(dist, min(K_NEIGHBOURS, len(avail_idx)))
        values = data.rain[day, avail_idx]
        pred[rows] = kriging(xy[avail_idx][order], values[order], xy[targets], params[months[day]])
    save_predictions(data, MODEL_NAME, fold, days, stations, pred)
    return params


def main():
    data = load_rain_data(sys.argv[1] if len(sys.argv) > 1 else "allyears")
    rows = []
    for fold in range(N_FOLDS):
        start = time.time()
        params = run_fold(data, fold)
        rows += [{"fold": fold, "month": m, "c_short": p[0], "l_short_km": p[1], "c_long": p[2], "l_long_km": p[3],
                  "nugget": 1 - p[0] - p[2]} for m, p in params.items()]
        print(f"fold {fold} done in {time.time() - start:.0f}s")
    RESULTS.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(rows)
    suffix = "" if data.variant == "allyears" else f"_{data.variant}"
    table.to_csv(RESULTS / f"nested_correlograms{suffix}.csv", index=False)
    print(table.groupby("month")[["c_short", "l_short_km", "c_long", "l_long_km", "nugget"]].mean().round(2))


if __name__ == "__main__":
    main()
