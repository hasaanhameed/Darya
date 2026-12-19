"""U1: virtual rain gauges where no gauge exists at all (exclusion-buffer test, ERA5 merging).

Earlier tests hide a gauge but keep its neighbours, so the nearest visible gauge is usually 20-50 km away. In an
empty region (Waziristan, Balochistan, Thar) it can be 100-300 km. Here every visible gauge within R km of the
target is also removed (a "buffer" cross-validation), for R = 0, 25, 50, 100, 150, 200 and 300 km, and these methods
are compared at the hidden gauge:

- climatology: the long-term monthly mean daily rain, interpolated (IDW) from gauges outside the buffer.
- kriging: nested-correlogram ordinary kriging (X1b) from gauges outside the buffer. Gauges only.
- era5: ERA5 reanalysis rain at the target point, as is. Needs no gauge.
- era5_scaled: ERA5 times a monthly gauge/ERA5 ratio, interpolated (IDW) from gauges outside the buffer
  (training years). A climatological bias correction.
- merged: ERA5 plus the kriged gauge-minus-ERA5 difference (residual kriging, the "conditional merging" of
  Sinclair and Pegram 2005). Far from gauges the kriged difference shrinks to its mean, so it falls back to
  bias-corrected ERA5; near gauges it follows them.

ERA5's day is lined up with the PMD reporting day by the lag (-1, 0, +1) with the highest training-year
correlation. Scored on hidden gauges (5 random station folds), test days 2010-2015.
Run from this folder: python u1_ungauged_regions.py   (after u0_fetch_era5_points.py)
"""

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import N_FOLDS, load_rain_data, test_targets  # noqa: E402
from rain_metrics import score  # noqa: E402
from run_rain_classic import projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, kriging  # noqa: E402

ERA5_FILE = Path("C:/Darya/data/derived/novel_methods/era5_pmd_points.csv")
RESULTS = Path(__file__).parent / "results" / "u1"
BUFFERS_KM = [0, 25, 50, 100, 150, 200, 300]
K_NEIGHBOURS = 15


def load_era5(data):
    era5 = pd.read_csv(ERA5_FILE, parse_dates=["date"])
    wide = era5.pivot(index="date", columns="station_id", values="era5_rain_mm")
    return wide.reindex(index=data.dates, columns=data.station_ids).to_numpy(np.float64)


def align_era5(data, era5):
    """Shift ERA5 by the lag that best matches the gauges on training days."""
    best = None
    for lag in (-1, 0, 1):
        shifted = np.roll(era5, lag, axis=0)
        ok = data.is_train_day[:, None] & ~np.isnan(data.rain) & ~np.isnan(shifted)
        r = np.corrcoef(data.rain[ok], shifted[ok])[0, 1]
        if best is None or r > best[1]:
            best = (lag, r)
    print(f"ERA5 lag {best[0]} days (training r = {best[1]:.3f})")
    return np.roll(era5, best[0], axis=0), best[0]


def nearest_available(dist_row, available, k):
    """Per day, indices of the k nearest available candidates. dist_row: candidates; available: days x candidates."""
    order = np.argsort(dist_row)
    avail_sorted = available[:, order]
    rank = np.cumsum(avail_sorted, axis=1)
    pick = avail_sorted & (rank <= k)
    n_days = available.shape[0]
    out = np.full((n_days, k), -1)
    counts = pick.sum(1)
    rows, cols = np.nonzero(pick)
    slot = np.concatenate([np.arange(c) for c in counts]) if len(rows) else np.array([], int)
    out[rows, slot] = order[cols]
    return out, counts


def krige_days(xy, values, candidates, target_xy, picks, counts, month_of_day, params):
    """Kriging per day with that day's picked neighbours (rows with < 3 neighbours get NaN)."""
    pred = np.full(len(picks), np.nan)
    for n_k in np.unique(counts):
        if n_k < 3:
            continue
        rows = np.flatnonzero(counts == n_k)
        idx = candidates[picks[rows, :n_k]]
        vals = values[rows[:, None], idx]
        for month in np.unique(month_of_day[rows]):
            sel = month_of_day[rows] == month
            r = rows[sel]
            pred[r] = kriging(xy[idx[sel]], vals[sel], np.repeat(target_xy[None], sel.sum(), 0), params[month])
    return pred



def idw_by_month(values_by_month, weights):
    """Inverse-distance average of a 12 x stations table, ignoring missing entries."""
    have = ~np.isnan(values_by_month)
    return np.nansum(values_by_month * weights, axis=1) / np.sum(have * weights, axis=1)


def run_fold(data, era5, xy, fold):
    visible = data.visible_stations(fold)
    months = data.dates.month.to_numpy()
    rain_params = fit_monthly_nested(data, visible)
    resid = data.rain - era5
    resid_params = fit_monthly_nested(dataclasses.replace(data, rain=resid), visible)
    train = data.is_train_day
    # monthly gauge/ERA5 ratio per visible gauge (training years)
    ratio = np.full((12, data.rain.shape[1]), np.nan)
    monthly_mean = np.full((12, data.rain.shape[1]), np.nan)
    for m in range(1, 13):
        rows = train & (months == m)
        both = ~np.isnan(data.rain[rows]) & ~np.isnan(era5[rows])
        gauge_mean = np.nanmean(np.where(both, data.rain[rows], np.nan), axis=0)
        era5_mean = np.nanmean(np.where(both, era5[rows], np.nan), axis=0)
        ratio[m - 1] = np.clip(gauge_mean / np.maximum(era5_mean, 0.05), 0.2, 5)
        monthly_mean[m - 1] = np.nanmean(data.rain[rows], axis=0)

    days, stations = test_targets(data, fold)
    test_days = np.unique(days)
    rows_out = []
    for s in np.unique(stations):
        s_days = days[stations == s]
        for buffer_km in BUFFERS_KM:
            candidates = np.flatnonzero(visible & (data.distance_km[s] > buffer_km))
            if len(candidates) < 3:
                continue
            dist = data.distance_km[s, candidates]
            # kriging and residual kriging on the target's test days
            available = ~np.isnan(data.rain[np.ix_(s_days, candidates)])
            picks, counts = nearest_available(dist, available, K_NEIGHBOURS)
            mon = months[s_days]
            krig = krige_days(xy, data.rain[s_days], candidates, xy[s], picks, counts, mon, rain_params)
            avail_res = available & ~np.isnan(era5[np.ix_(s_days, candidates)])
            picks_r, counts_r = nearest_available(dist, avail_res, K_NEIGHBOURS)
            res = krige_days(xy, resid[s_days], candidates, xy[s], picks_r, counts_r, mon, resid_params)
            # IDW of the monthly ratio from the 5 nearest candidates with a ratio
            near = candidates[np.argsort(dist)[:5]]
            w = 1 / np.maximum(data.distance_km[s, near], 1) ** 2
            ratio_t = idw_by_month(ratio[:, near], w)
            climatology_t = idw_by_month(monthly_mean[:, near], w)
            e_t = era5[s_days, s]
            rows_out.append(pd.DataFrame({
                "fold": fold, "station_id": data.station_ids[s], "buffer_km": buffer_km, "date": data.dates[s_days],
                "obs_mm": data.rain[s_days, s], "nearest_km": dist.min(),
                "climatology": climatology_t[mon - 1], "kriging": np.clip(krig, 0, None), "era5": e_t,
                "era5_scaled": e_t * ratio_t[mon - 1], "merged": np.clip(e_t + res, 0, None)}))
    return pd.concat(rows_out, ignore_index=True)


METHODS = ["climatology", "kriging", "era5", "era5_scaled", "merged"]


def summarise(table):
    out = []
    for buffer_km, g in table.groupby("buffer_km"):
        g = g.dropna(subset=METHODS)
        for method in METHODS:
            s = score(pd.DataFrame({"obs_mm": g["obs_mm"], "pred_mm": g[method], "date": g["date"],
                                    "station_id": g["station_id"]}))
            out.append({"buffer_km": buffer_km, "method": method, "n": len(g), "rmse_mm": s["rmse_mm"],
                        "r": s["r"], "kge": s["kge"], "heavy20_csi": s["heavy20_csi"],
                        "median_nearest_km": g.groupby("station_id")["nearest_km"].first().median()})
    return pd.DataFrame(out)


def skill_by_distance(table):
    """RMSE and correlation by distance to the nearest usable gauge, all buffers pooled."""
    table = table.dropna(subset=METHODS)
    bins = pd.cut(table["nearest_km"], [0, 25, 50, 100, 150, 200, 300, 1000])
    out = []
    for interval, g in table.groupby(bins, observed=True):
        for method in METHODS:
            out.append({"nearest_km": str(interval), "method": method, "n": len(g),
                        "rmse_mm": np.sqrt(np.mean((g[method] - g["obs_mm"]) ** 2)),
                        "r": np.corrcoef(g[method], g["obs_mm"])[0, 1]})
    return pd.DataFrame(out)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = load_rain_data("main")
    era5, lag = align_era5(data, load_era5(data))
    xy = projected_km(data.lat, data.lon)
    table = pd.concat([run_fold(data, era5, xy, fold) for fold in range(N_FOLDS)], ignore_index=True)
    table.to_pickle(Path("C:/Darya/data/derived/novel_methods/u1_predictions.pkl"))
    summary = summarise(table)
    summary.to_csv(RESULTS / "skill_by_buffer.csv", index=False)
    by_distance = skill_by_distance(table)
    by_distance.to_csv(RESULTS / "skill_by_nearest_gauge_distance.csv", index=False)
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(summary.pivot(index="buffer_km", columns="method", values="rmse_mm"))
        print(summary.pivot(index="buffer_km", columns="method", values="r"))
        print(summary.pivot(index="buffer_km", columns="method", values="heavy20_csi"))
        print(by_distance.pivot(index="nearest_km", columns="method", values="rmse_mm"))
        print(by_distance.pivot(index="nearest_km", columns="method", values="r"))


if __name__ == "__main__":
    main()
