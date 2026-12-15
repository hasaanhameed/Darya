"""X4: are some PMD rain records booked against the wrong day?

For every station and day, a "neighbour estimate" is made by nested kriging (X1b) from all other stations that
reported that day; the station itself is never used. If a station-year's readings line up better with the
neighbour estimate of the day before (or after) than with the same day, the readings are probably shifted by
a day (for example an 08:00-to-08:00 total booked against the wrong date).

Test per station-year (wet days only, June-September, at least 20 wet days):
  corr(obs(t), est(t + k)) for k = -1, 0, +1.
  k = -1 best means the reading belongs to the day before.
A station-year is flagged when the best k is not 0, it beats k = 0 by at least MIN_GAIN, and a bootstrap over
days puts the gain above 0 in at least 97.5% of resamples.

This is an audit of the data, not a forecast, so the correlogram is fitted on all years.
Then a sanity check: shifting the flagged station-years should improve their agreement with neighbours (by
construction) AND improve other stations' kriging estimates that use them as neighbours (not by construction).

Run from this folder: python x4_day_offset_qc.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import load_rain_data  # noqa: E402
from run_rain_classic import projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, kriging  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x4"
K_NEIGHBOURS = 15
WET_MM = 1.0
MIN_WET_DAYS = 20
MIN_GAIN = 0.10
N_BOOT = 500
SEED = 0


def neighbour_estimates(rain, data, params, xy):
    """Leave-self-out nested kriging estimate for every station on every day (NaN if under 3 neighbours)."""
    months = data.dates.month.to_numpy()
    est = np.full(rain.shape, np.nan)
    dist = data.distance_km.copy()
    np.fill_diagonal(dist, np.inf)
    for day in range(rain.shape[0]):
        avail = np.flatnonzero(~np.isnan(rain[day]))
        if len(avail) < 4:
            continue
        targets = np.arange(rain.shape[1])
        d = dist[np.ix_(targets, avail)]
        k = min(K_NEIGHBOURS, len(avail) - 1)
        order = np.argsort(d, axis=1)[:, :k]  # self has distance inf, so it is never picked while k < len(avail)
        values = rain[day, avail]
        est[day] = np.clip(kriging(xy[avail][order], values[order], xy[targets], params[months[day]]), 0, None)
    return est


def lag_correlations(obs, est, rows):
    """corr(obs[t], est[t+k]) over the given day indices, k in -1, 0, +1."""
    out = {}
    for k in (-1, 0, 1):
        shifted = rows + k
        ok = (shifted >= 0) & (shifted < len(est))
        x, y = obs[rows[ok]], est[shifted[ok]]
        good = ~np.isnan(x) & ~np.isnan(y)
        out[k] = np.corrcoef(x[good], y[good])[0, 1] if good.sum() > 10 else np.nan
    return out


def bootstrap_gain(obs, est, rows, k, rng):
    gains = []
    for _ in range(N_BOOT):
        pick = rng.choice(rows, len(rows))
        c = lag_correlations(obs, est, pick)
        gains.append(c[k] - c[0])
    return np.mean(np.array(gains) > 0)


def audit(data, rain, est):
    rng = np.random.default_rng(SEED)
    years = data.dates.year.to_numpy()
    monsoon = np.isin(data.dates.month.to_numpy(), [6, 7, 8, 9])
    rows_out = []
    for s in range(rain.shape[1]):
        for year in np.unique(years):
            rows = np.flatnonzero((years == year) & monsoon & ~np.isnan(rain[:, s]))
            wet = (rain[rows, s] >= WET_MM).sum()
            if wet < MIN_WET_DAYS:
                continue
            c = lag_correlations(rain[:, s], est[:, s], rows)
            best = max((-1, 0, 1), key=lambda k: -np.inf if np.isnan(c[k]) else c[k])
            row = {"station_id": data.station_ids[s], "year": year, "monsoon_days": len(rows), "wet_days": int(wet),
                   "corr_prev_day": c[-1], "corr_same_day": c[0], "corr_next_day": c[1], "best_shift": best}
            row["gain"] = c[best] - c[0]
            row["flagged"] = False
            if best != 0 and row["gain"] >= MIN_GAIN:
                row["boot_share_positive"] = bootstrap_gain(rain[:, s], est[:, s], rows, best, rng)
                row["flagged"] = row["boot_share_positive"] >= 0.975
            rows_out.append(row)
    return pd.DataFrame(rows_out)


def audit_stations(data, rain, est):
    """The same test with all monsoon days of a station pooled (more power, but assumes one fixed offset)."""
    rng = np.random.default_rng(SEED)
    monsoon = np.isin(data.dates.month.to_numpy(), [6, 7, 8, 9])
    rows_out = []
    for s in range(rain.shape[1]):
        rows = np.flatnonzero(monsoon & ~np.isnan(rain[:, s]))
        if (rain[rows, s] >= WET_MM).sum() < MIN_WET_DAYS:
            continue
        c = lag_correlations(rain[:, s], est[:, s], rows)
        best = max((-1, 0, 1), key=lambda k: -np.inf if np.isnan(c[k]) else c[k])
        row = {"station_id": data.station_ids[s], "monsoon_days": len(rows), "corr_prev_day": c[-1],
               "corr_same_day": c[0], "corr_next_day": c[1], "best_shift": best, "gain": c[best] - c[0],
               "flagged": False}
        if best != 0:
            row["boot_share_positive"] = bootstrap_gain(rain[:, s], est[:, s], rows, best, rng)
            row["flagged"] = row["boot_share_positive"] >= 0.975
        rows_out.append(row)
    return pd.DataFrame(rows_out)


def apply_shifts(data, rain, flags):
    """Move each flagged station-year's readings by its best shift (reading of day t belongs to day t + k)."""
    fixed = rain.copy()
    years = data.dates.year.to_numpy()
    col = {sid: i for i, sid in enumerate(data.station_ids)}
    for _, f in flags[flags["flagged"]].iterrows():
        s, k = col[f["station_id"]], int(f["best_shift"])
        rows = np.flatnonzero(years == f["year"])
        fixed[rows, s] = np.nan
        src = rows[(rows + k >= 0) & (rows + k < len(rain))]
        fixed[src + k, s] = rain[src, s]
    return fixed


def neighbour_effect(data, rain, fixed, est, est_fixed, flags):
    """For stations that were NOT flagged: does their leave-self-out estimate improve after the fix?
    Scored on monsoon days in years with at least one flagged station."""
    flagged_years = flags.loc[flags["flagged"], "year"].unique()
    years = data.dates.year.to_numpy()
    monsoon = np.isin(data.dates.month.to_numpy(), [6, 7, 8, 9])
    flagged_pairs = set(zip(flags.loc[flags["flagged"], "station_id"], flags.loc[flags["flagged"], "year"]))
    rows = []
    for year in flagged_years:
        day_rows = np.flatnonzero((years == year) & monsoon)
        for s, sid in enumerate(data.station_ids):
            if (sid, year) in flagged_pairs:
                continue
            obs = rain[day_rows, s]
            ok = ~np.isnan(obs) & ~np.isnan(est[day_rows, s]) & ~np.isnan(est_fixed[day_rows, s])
            if ok.sum() < 30:
                continue
            rows.append({"year": year, "station_id": sid, "n": int(ok.sum()),
                         "rmse_before": np.sqrt(((obs[ok] - est[day_rows, s][ok]) ** 2).mean()),
                         "rmse_after": np.sqrt(((obs[ok] - est_fixed[day_rows, s][ok]) ** 2).mean())})
    return pd.DataFrame(rows)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = load_rain_data("allyears")
    xy = projected_km(data.lat, data.lon)
    every_station = np.ones(len(xy), bool)
    params = fit_monthly_nested(data, every_station)  # allyears variant: every day counts, fine for an audit
    rain = data.rain
    est = neighbour_estimates(rain, data, params, xy)
    flags = audit(data, rain, est)
    flags.to_csv(RESULTS / "station_year_offsets.csv", index=False)
    flagged = flags[flags["flagged"]]
    print(f"station-years audited: {len(flags)}, flagged: {len(flagged)} "
          f"({(flagged['best_shift'] == -1).sum()} belong to the previous day, "
          f"{(flagged['best_shift'] == 1).sum()} to the next day)")
    print(flagged.round(3).to_string(index=False))
    by_year = flags.groupby("year").agg(audited=("flagged", "size"), flagged=("flagged", "sum"))
    by_year.to_csv(RESULTS / "flags_by_year.csv")
    print(by_year.T.to_string())

    stations = audit_stations(data, rain, est)
    stations.to_csv(RESULTS / "station_offsets_all_years.csv", index=False)
    print(f"stations audited over all years: {len(stations)}, best shift: "
          f"{stations['best_shift'].value_counts().to_dict()}, flagged: {int(stations['flagged'].sum())}")

    fixed = apply_shifts(data, rain, flags)
    est_fixed = neighbour_estimates(fixed, data, params, xy)
    effect = neighbour_effect(data, rain, fixed, est, est_fixed, flags)
    effect.to_csv(RESULTS / "neighbour_effect.csv", index=False)
    if len(effect):
        change = effect["rmse_after"] - effect["rmse_before"]
        print(f"unflagged stations in affected years: {len(effect)}; RMSE change median {change.median():+.3f} mm, "
              f"mean {change.mean():+.3f} mm, improved {(change < 0).mean():.0%}")


if __name__ == "__main__":
    main()
