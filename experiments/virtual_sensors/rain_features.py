"""Features for learned rain virtual gauges.

One sample = one (station, day). Its inputs come only from *other* visible stations on that day
(plus yesterday), never from the station itself. In training, targets are visible stations and
each one's own value is excluded from its neighbours. In testing, targets are the hidden stations.

Two views of the same samples:
- `flat`: a table for tree / linear models and the MLP
- `neigh` + `context`: a set of K neighbour tokens plus target-level context, for set/attention models
"""

from dataclasses import dataclass

import numpy as np

from rain_data import CACHE_DIR, RainData, test_targets
from run_rain_classic import (fit_monthly_correlograms, idw, monthly_climatology, ordinary_kriging,
                              projected_km)

K = 10
NEIGH_FIELDS = ["value_mm", "dist_km", "dx_km", "dy_km", "delev_m", "clim_mm"]
CONTEXT_FIELDS = ["lat", "lon", "elev_m", "doy_sin", "doy_cos", "n_within_100km", "n_within_300km",
                  "n_reporting", "idw_p1", "idw_p2", "idw_p3", "kriging", "mean_k", "max_k", "std_k",
                  "frac_wet_k", "regional_mean_300km", "interp_clim_mm", "idw_p2_yesterday",
                  "dist_nearest_km"]


@dataclass
class SampleSet:
    neigh: np.ndarray  # n x K x len(NEIGH_FIELDS)
    context: np.ndarray  # n x len(CONTEXT_FIELDS)
    y_mm: np.ndarray
    days: np.ndarray
    stations: np.ndarray

    @property
    def flat(self) -> np.ndarray:
        return np.concatenate([self.context, self.neigh.reshape(len(self.neigh), -1)], axis=1)


def flat_feature_names():
    return CONTEXT_FIELDS + [f"n{k}_{f}" for k in range(K) for f in NEIGH_FIELDS]


def build_samples(data: RainData, visible, days, stations, clim, correlograms) -> SampleSet:
    xy = projected_km(data.lat, data.lon)
    months = data.dates.month.to_numpy()
    doy = data.dates.dayofyear.to_numpy()
    n = len(days)
    neigh = np.full((n, K, len(NEIGH_FIELDS)), np.nan, dtype=np.float32)
    context = np.full((n, len(CONTEXT_FIELDS)), np.nan, dtype=np.float32)

    for day in np.unique(days):
        rows = np.flatnonzero(days == day)
        targets = stations[rows]
        avail_idx = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        if len(avail_idx) < 2:
            continue
        dist = data.distance_km[np.ix_(targets, avail_idx)].copy()
        dist[targets[:, None] == avail_idx[None, :]] = np.inf  # never use the target itself
        k = min(K, len(avail_idx) - 1)
        order = np.argsort(dist, axis=1)[:, :k]
        nb = avail_idx[order]  # station index of each neighbour
        d_k = np.take_along_axis(dist, order, axis=1)
        v_k = data.rain[day, nb]
        clim_k = clim[months[day] - 1, nb]

        neigh[rows, :k, 0] = v_k
        neigh[rows, :k, 1] = d_k
        neigh[rows, :k, 2] = xy[nb, 0] - xy[targets, 0][:, None]
        neigh[rows, :k, 3] = xy[nb, 1] - xy[targets, 1][:, None]
        neigh[rows, :k, 4] = data.elevation_m[nb] - data.elevation_m[targets][:, None]
        neigh[rows, :k, 5] = clim_k

        finite = np.isfinite(dist)
        nugget, range_km = correlograms[months[day]]
        has_clim = ~np.isnan(clim_k)
        clim_w = np.where(has_clim, 1.0 / np.maximum(d_k, 1.0) ** 2, 0.0)
        interp_clim = (clim_w * np.nan_to_num(clim_k)).sum(1) / np.maximum(clim_w.sum(1), 1e-12)
        interp_clim[clim_w.sum(1) == 0] = np.nan

        yesterday = day - 1
        y_idw = np.full(len(rows), np.nan)
        if yesterday >= 0:
            y_avail = np.flatnonzero(visible & ~np.isnan(data.rain[yesterday]))
            if len(y_avail) >= 2:
                y_dist = data.distance_km[np.ix_(targets, y_avail)].copy()
                y_dist[targets[:, None] == y_avail[None, :]] = np.inf
                y_order = np.argsort(y_dist, axis=1)[:, :K]
                y_idw = idw(data.rain[yesterday, y_avail[y_order]], np.take_along_axis(y_dist, y_order, 1), 2)

        within_300 = (dist <= 300)
        vals_all = data.rain[day, avail_idx]
        regional = (within_300 * vals_all[None, :]).sum(1) / np.maximum(within_300.sum(1), 1)
        regional[within_300.sum(1) == 0] = np.nan

        context[rows] = np.column_stack([
            data.lat[targets], data.lon[targets], data.elevation_m[targets],
            np.full(len(rows), np.sin(2 * np.pi * doy[day] / 365.25)),
            np.full(len(rows), np.cos(2 * np.pi * doy[day] / 365.25)),
            ((dist <= 100) & finite).sum(1), within_300.sum(1), np.full(len(rows), len(avail_idx)),
            idw(v_k, d_k, 1), idw(v_k, d_k, 2), idw(v_k, d_k, 3),
            ordinary_kriging(xy[nb], v_k, xy[targets], nugget, range_km),
            v_k.mean(1), v_k.max(1), v_k.std(1), (v_k >= 1.0).mean(1),
            regional, interp_clim, y_idw, d_k[:, 0],
        ])
    return SampleSet(neigh, context, data.rain[days, stations].astype(np.float32), days, stations)


def fold_samples(data: RainData, fold: int) -> tuple[SampleSet, SampleSet]:
    """Training samples (visible stations) and test samples (hidden stations) for one fold. Cached per variant."""
    cache = CACHE_DIR / "features" / f"fold{fold}_{data.variant}.npz"
    if cache.exists():
        z = np.load(cache)
        return (SampleSet(z["tr_neigh"], z["tr_context"], z["tr_y"], z["tr_days"], z["tr_stations"]),
                SampleSet(z["te_neigh"], z["te_context"], z["te_y"], z["te_days"], z["te_stations"]))

    visible = data.visible_stations(fold)
    clim = monthly_climatology(data, visible)
    correlograms = fit_monthly_correlograms(data, visible)

    tr_days, tr_stations = np.nonzero(~np.isnan(data.rain) & data.is_train_day[:, None] & visible[None, :])
    train = build_samples(data, visible, tr_days, tr_stations, clim, correlograms)
    keep = ~np.isnan(train.context[:, CONTEXT_FIELDS.index("idw_p2")])
    train = SampleSet(train.neigh[keep], train.context[keep], train.y_mm[keep], tr_days[keep], tr_stations[keep])

    te_days, te_stations = test_targets(data, fold)
    test = build_samples(data, visible, te_days, te_stations, clim, correlograms)

    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache, tr_neigh=train.neigh, tr_context=train.context, tr_y=train.y_mm, tr_days=train.days,
             tr_stations=train.stations, te_neigh=test.neigh, te_context=test.context, te_y=test.y_mm,
             te_days=test.days, te_stations=test.stations)
    return train, test


if __name__ == "__main__":
    import time
    import sys
    from rain_data import N_FOLDS, load_rain_data
    data = load_rain_data(sys.argv[1] if len(sys.argv) > 1 else "main")
    for fold in range(N_FOLDS):
        start = time.time()
        train, test = fold_samples(data, fold)
        print(f"fold {fold}: train {len(train.y_mm)}, test {len(test.y_mm)}, "
              f"test NaN idw {np.isnan(test.context[:, 9]).sum()}, {time.time() - start:.0f}s")
