"""Classical spatial interpolators for rain virtual gauges (no machine learning).

Models:
- nearest: the nearest visible gauge's value
- idw_p1 / idw_p2 / idw_p3: inverse-distance weighting over the 10 nearest visible gauges
- cai_idw: climatology-aided IDW. Interpolate each neighbour's ratio to its own monthly mean,
  then multiply by the IDW of the neighbours' monthly means
- kriging_ok: ordinary kriging over the 15 nearest gauges, with an exponential correlogram
  fitted per calendar month on training days
- rbf_tps: thin-plate spline through all visible gauges (scipy RBFInterpolator, smoothed)
"""

import time

import numpy as np
import pandas as pd
from scipy.interpolate import RBFInterpolator
from scipy.optimize import curve_fit

from rain_data import N_FOLDS, RESULTS_DIR, load_rain_data, save_predictions, test_targets

K_IDW = 10
K_KRIGING = 15


def projected_km(lat, lon):
    return np.column_stack([lon * 111.32 * np.cos(np.radians(30.0)), lat * 110.57])


def monthly_climatology(data, visible):
    """Mean rain per station and calendar month, training days only. Shape 12 x stations."""
    months = data.dates.month.to_numpy()
    clim = np.full((12, data.rain.shape[1]), np.nan)
    for m in range(1, 13):
        rows = data.is_train_day & (months == m)
        clim[m - 1] = np.nanmean(data.rain[rows], axis=0)
    clim[:, ~visible] = np.nan
    return clim


def fit_monthly_correlograms(data, visible):
    """Fit rho(d) = (1 - nugget) * exp(-d / range_km) per calendar month on visible stations' training days."""
    months = data.dates.month.to_numpy()
    idx = np.flatnonzero(visible)
    params = {}
    for m in range(1, 13):
        block = data.rain[np.ix_(data.is_train_day & (months == m), idx)]
        frame = pd.DataFrame(block)
        corr = frame.corr(min_periods=200).to_numpy()
        dist = data.distance_km[np.ix_(idx, idx)]
        upper = np.triu_indices(len(idx), k=1)
        d, r = dist[upper], corr[upper]
        ok = ~np.isnan(r)
        model = lambda x, nugget, range_km: (1 - nugget) * np.exp(-x / range_km)
        (nugget, range_km), _ = curve_fit(model, d[ok], r[ok], p0=[0.3, 200], bounds=([0, 5], [0.99, 5000]))
        params[m] = (nugget, range_km)
    return params


def idw(values, dist, power):
    weights = 1.0 / np.maximum(dist, 1.0) ** power
    return (weights * values).sum(axis=1) / weights.sum(axis=1)


def nearest_visible(dist_rows, k):
    order = np.argsort(dist_rows, axis=1)[:, :k]
    return order, np.take_along_axis(dist_rows, order, axis=1)


def ordinary_kriging(xy_neigh, values, xy_target, nugget, range_km):
    """Batch ordinary kriging. xy_neigh: (n, k, 2), values: (n, k), xy_target: (n, 2)."""
    n, k, _ = xy_neigh.shape
    d_nn = np.linalg.norm(xy_neigh[:, :, None, :] - xy_neigh[:, None, :, :], axis=-1)
    d_nt = np.linalg.norm(xy_neigh - xy_target[:, None, :], axis=-1)
    cov_nn = (1 - nugget) * np.exp(-d_nn / range_km) + nugget * np.eye(k)[None]
    cov_nt = (1 - nugget) * np.exp(-d_nt / range_km)
    system = np.zeros((n, k + 1, k + 1))
    system[:, :k, :k] = cov_nn
    system[:, :k, k] = 1
    system[:, k, :k] = 1
    rhs = np.concatenate([cov_nt, np.ones((n, 1))], axis=1)
    weights = np.linalg.solve(system, rhs[..., None])[:, :k, 0]
    return (weights * values).sum(axis=1)


def run_fold(data, fold, predictions):
    visible = data.visible_stations(fold)
    days, stations = test_targets(data, fold)
    clim = monthly_climatology(data, visible)
    correlograms = fit_monthly_correlograms(data, visible)
    xy = projected_km(data.lat, data.lon)
    months = data.dates.month.to_numpy()
    out = {name: np.zeros(len(days)) for name in predictions}

    for day in np.unique(days):
        rows = np.flatnonzero(days == day)
        targets = stations[rows]
        available = visible & ~np.isnan(data.rain[day])
        avail_idx = np.flatnonzero(available)
        dist = data.distance_km[np.ix_(targets, avail_idx)]
        values_all = data.rain[day, avail_idx]
        month = months[day]

        order, dist_k = nearest_visible(dist, min(K_IDW, len(avail_idx)))
        vals_k = values_all[order]
        out["nearest"][rows] = vals_k[:, 0]
        for p in (1, 2, 3):
            out[f"idw_p{p}"][rows] = idw(vals_k, dist_k, p)

        # CAI uses only neighbours with a training-period climatology (new stations have none).
        has_clim = ~np.isnan(clim[month - 1, avail_idx])
        if has_clim.sum() >= 3:
            order_c, dist_c = nearest_visible(dist[:, has_clim], min(K_IDW, has_clim.sum()))
            vals_c = values_all[has_clim][order_c]
            clim_c = clim[month - 1, avail_idx[has_clim]][order_c]
            ratio = np.where(clim_c > 0, vals_c / np.maximum(clim_c, 1e-3), 0.0)
            out["cai_idw"][rows] = idw(ratio, dist_c, 2) * idw(clim_c, dist_c, 2)
        else:
            out["cai_idw"][rows] = out["idw_p2"][rows]

        order_kr, _ = nearest_visible(dist, min(K_KRIGING, len(avail_idx)))
        nugget, range_km = correlograms[month]
        out["kriging_ok"][rows] = ordinary_kriging(
            xy[avail_idx][order_kr], values_all[order_kr], xy[targets], nugget, range_km)

        if len(avail_idx) >= 10:
            rbf = RBFInterpolator(xy[avail_idx], values_all, kernel="thin_plate_spline", smoothing=50.0)
            out["rbf_tps"][rows] = rbf(xy[targets])
        else:
            out["rbf_tps"][rows] = out["idw_p2"][rows]

    for name, pred in out.items():
        save_predictions(data, name, fold, days, stations, pred)
    return correlograms


def main():
    import sys
    data = load_rain_data(sys.argv[1] if len(sys.argv) > 1 else "main")
    names = ["nearest", "idw_p1", "idw_p2", "idw_p3", "cai_idw", "kriging_ok", "rbf_tps"]
    correlogram_rows = []
    for fold in range(N_FOLDS):
        start = time.time()
        params = run_fold(data, fold, names)
        correlogram_rows += [{"fold": fold, "month": m, "nugget": p[0], "range_km": p[1]} for m, p in params.items()]
        print(f"fold {fold} done in {time.time() - start:.0f}s")
    RESULTS_DIR.mkdir(exist_ok=True)
    pd.DataFrame(correlogram_rows).to_csv(RESULTS_DIR / f"rain_correlograms_{data.variant}.csv", index=False)


if __name__ == "__main__":
    main()
