"""X11: re-score the rain virtual gauges on the 97 Indus-basin stations only.

The rain leaderboard scores all 120 PMD stations, but 23 lie outside the Indus basin (coastal Sindh and
Balochistan, mostly drier and sparser). Darya only needs the Indus. Predictions are unchanged (every model still
uses every visible gauge as a neighbour); only the scored rows are restricted to Indus-basin hidden gauges.

Outputs: the leaderboard on both sets of stations with each model's rank, and a day-block bootstrap of the RMSE
difference for the kriging variants against ordinary kriging on the Indus rows.
Run from this folder: python x11_indus_rescore.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import CACHE_DIR, PRED_DIR, load_predictions  # noqa: E402
from rain_metrics import score  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x11"
VARIANTS = ["", "@allyears"]  # the main setting and the all-years setting
PAIRS = [("kriging_nested", "kriging_ok"), ("kriging_auto", "kriging_ok"),
         ("kriging_nested@allyears", "kriging_ok@allyears"), ("kriging_auto@allyears", "kriging_ok@allyears"),
         ("kriging_auto@allyears", "mlp_mm@allyears")]
N_BOOT = 1000


def models_for(suffix):
    names = sorted({p.name.split("__fold")[0] for p in PRED_DIR.glob("*__fold0.pkl")})
    if suffix:
        return [n for n in names if n.endswith(suffix)]
    return [n for n in names if "@" not in n]


def rmse_difference(a, b, rows, seed=0):
    merged = a[rows].merge(b, on=["date", "station_id"], suffixes=("_a", "_b"))
    sq = pd.DataFrame({"date": merged["date"], "a": (merged["pred_mm_a"] - merged["obs_mm_a"]) ** 2,
                       "b": (merged["pred_mm_b"] - merged["obs_mm_b"]) ** 2}).groupby("date").agg(["sum", "size"])
    sum_a, sum_b, n = sq[("a", "sum")].to_numpy(), sq[("b", "sum")].to_numpy(), sq[("a", "size")].to_numpy()
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(n), size=(N_BOOT, len(n)))
    diffs = np.sqrt(sum_a[picks].sum(1) / n[picks].sum(1)) - np.sqrt(sum_b[picks].sum(1) / n[picks].sum(1))
    point = np.sqrt(sum_a.sum() / n.sum()) - np.sqrt(sum_b.sum() / n.sum())
    return point, *np.quantile(diffs, [0.025, 0.975])


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    stations = pd.read_csv(CACHE_DIR / "pmd_stations.csv")
    indus = set(stations.loc[stations["basin"] == "indus", "id"])
    rows = []
    for suffix in VARIANTS:
        for name in models_for(suffix):
            try:
                pred = load_predictions(name)
            except FileNotFoundError:
                continue
            in_indus = pred["station_id"].isin(indus)
            for subset, part in [("all_120", pred), ("indus_97", pred[in_indus])]:
                s = score(part)
                rows.append({"model": name, "subset": subset, "n": len(part), "rmse_mm": s["rmse_mm"], "r": s["r"],
                             "kge": s["kge"], "heavy20_csi": s["heavy20_csi"]})
    board = pd.DataFrame(rows)
    board["rank"] = board.groupby(["subset", board["model"].str.contains("@allyears")])["rmse_mm"].rank()
    wide = board.pivot(index="model", columns="subset", values=["rmse_mm", "r", "rank"])
    wide.columns = [f"{a}_{b}" for a, b in wide.columns]
    wide = wide.sort_values("rmse_mm_indus_97")
    wide.to_csv(RESULTS / "leaderboard_all_vs_indus.csv")

    diffs = []
    for cand, base in PAIRS:
        a, b = load_predictions(cand), load_predictions(base)
        for subset, rows_mask in [("all_120", np.ones(len(a), bool)), ("indus_97", a["station_id"].isin(indus))]:
            point, low, high = rmse_difference(a, b, rows_mask)
            diffs.append({"candidate": cand, "baseline": base, "subset": subset, "rmse_diff": point,
                          "ci_low": low, "ci_high": high})
    pd.DataFrame(diffs).to_csv(RESULTS / "kriging_differences.csv", index=False)
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(wide.head(15).to_string())
        print(pd.DataFrame(diffs).to_string(index=False))
        print("rank correlation all vs indus (main):",
              wide.filter(like="rank").dropna().corr(method="spearman").iloc[0, 1].round(3))


if __name__ == "__main__":
    main()
