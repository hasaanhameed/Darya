"""X1: how good can a rain virtual gauge ever be?

Three questions, all on PMD daily rain (clean rows, 1981-2015):
1. Ceiling. Gauge pairs under 5 km apart see almost the same rain. Their correlation estimates how much of a
   gauge's daily reading is shared signal and how much is local noise (the "nugget"). A perfect interpolator
   with infinitely dense neighbours recovers only the shared part, so its best possible correlation with the
   gauge is sqrt(pair correlation at distance 0).
2. Timescale. How fast does virtual-gauge skill rise when daily values are summed into 3-, 5-, 10- and 30-day
   totals? Uses the saved kriging and IDW predictions from the virtual-sensor experiments.
3. Heavy-rain horizon. Does heavy rain decorrelate faster with distance than ordinary rain? Tail dependence
   chi(u) = P(B above its u-quantile | A above its u-quantile), per gauge pair, monsoon days only.

Run from this folder: python x1_rain_ceiling.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import load_predictions, load_rain_data  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x1"
MIN_OVERLAP_DAYS = 300
DISTANCE_BINS_KM = [0, 5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 500]
WINDOWS_DAYS = [1, 3, 5, 10, 30]
MONSOON_MONTHS = [6, 7, 8, 9]


def pair_table(data) -> pd.DataFrame:
    """One row per gauge pair: distance, daily correlation, tail dependence (monsoon days)."""
    rain = data.rain
    monsoon = np.isin(data.dates.month, MONSOON_MONTHS)
    rows = []
    n = rain.shape[1]
    for a in range(n):
        for b in range(a + 1, n):
            both = ~np.isnan(rain[:, a]) & ~np.isnan(rain[:, b])
            if both.sum() < MIN_OVERLAP_DAYS:
                continue
            x, y = rain[both, a], rain[both, b]
            row = {"a": data.station_ids[a], "b": data.station_ids[b], "distance_km": data.distance_km[a, b],
                   "overlap_days": int(both.sum()), "corr": np.corrcoef(x, y)[0, 1]}
            xm, ym = rain[both & monsoon, a], rain[both & monsoon, b]
            for u in (0.90, 0.95, 0.99):
                qx, qy = np.quantile(xm, u), np.quantile(ym, u)
                exceed_x = xm > qx
                row[f"chi_{int(u * 100)}"] = (ym[exceed_x] > qy).mean() if exceed_x.sum() >= 5 and qy > 0 else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def fit_decay(distance, value):
    """Fit value = sill * exp(-d / length). Returns (sill, length_km)."""
    ok = ~np.isnan(value)
    model = lambda d, sill, length: sill * np.exp(-d / length)
    (sill, length), _ = curve_fit(model, distance[ok], value[ok], p0=[0.8, 100], bounds=([0, 1], [1.5, 5000]))
    return sill, length


def ceiling(pairs: pd.DataFrame) -> dict:
    close = pairs[pairs["distance_km"] < 5]
    sill, length = fit_decay(pairs["distance_km"].to_numpy(), pairs["corr"].to_numpy())
    return {
        "close_pairs": len(close),
        "close_pair_corr_median": close["corr"].median(),
        "close_pair_corr_q25": close["corr"].quantile(0.25),
        "close_pair_corr_q75": close["corr"].quantile(0.75),
        "fitted_corr_at_0km": sill,
        "fitted_corr_length_km": length,
        # A perfect, infinitely dense interpolator recovers only the shared signal.
        "ceiling_r_from_close_pairs": np.sqrt(close["corr"].median()),
        "ceiling_r_from_fit": np.sqrt(sill),
    }


def skill_by_window(model: str) -> pd.DataFrame:
    """Correlation and RMSE of a saved model's predictions after summing into non-overlapping windows.
    A window counts only if all its days have an observation (no gap filling)."""
    pred = load_predictions(model)
    pred = pred.sort_values(["station_id", "date"])
    rows = []
    for window in WINDOWS_DAYS:
        start = pd.Timestamp("2010-01-01")
        pred["window"] = (pred["date"] - start).dt.days // window
        grouped = pred.groupby(["station_id", "window"]).agg(obs=("obs_mm", "sum"), pred=("pred_mm", "sum"),
                                                             days=("obs_mm", "size"))
        full = grouped[grouped["days"] == window]
        rows.append({"model": model, "window_days": window, "n": len(full),
                     "r": np.corrcoef(full["obs"], full["pred"])[0, 1],
                     "rmse_mm": np.sqrt(((full["obs"] - full["pred"]) ** 2).mean()),
                     "rmse_pct_of_mean": 100 * np.sqrt(((full["obs"] - full["pred"]) ** 2).mean()) / full["obs"].mean()})
    return pd.DataFrame(rows)


def binned(pairs: pd.DataFrame) -> pd.DataFrame:
    pairs = pairs.copy()
    pairs["bin"] = pd.cut(pairs["distance_km"], DISTANCE_BINS_KM)
    return pairs.groupby("bin", observed=True).agg(
        pairs=("corr", "size"), corr=("corr", "median"), chi_90=("chi_90", "median"),
        chi_95=("chi_95", "median"), chi_99=("chi_99", "median")).reset_index()


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = load_rain_data("main")
    pairs = pair_table(data)
    pairs.to_csv(RESULTS / "pairs.csv", index=False)

    summary = ceiling(pairs)
    for column in ["chi_90", "chi_95", "chi_99"]:
        sill, length = fit_decay(pairs["distance_km"].to_numpy(), pairs[column].to_numpy())
        summary[f"{column}_at_0km"], summary[f"{column}_length_km"] = sill, length
    pd.Series(summary).to_csv(RESULTS / "ceiling_summary.csv", header=["value"])

    by_distance = binned(pairs)
    by_distance.to_csv(RESULTS / "dependence_by_distance.csv", index=False)

    windows = pd.concat([skill_by_window(m) for m in ["kriging_ok", "idw_p2", "lightgbm_mm"]])
    windows.to_csv(RESULTS / "skill_by_window.csv", index=False)

    print(pd.Series(summary).round(3).to_string())
    print(by_distance.round(3).to_string())
    print(windows.round(3).to_string())


if __name__ == "__main__":
    main()
