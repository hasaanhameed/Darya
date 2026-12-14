"""X13: do the rain results hold when the hidden-gauge folds are drawn differently?

Every rain score so far used one random split of the 120 gauges into 5 folds (seed 42). Four more splits
(seed1-seed4) were run for ordinary, nested and auto kriging (run_rain_classic, x1b, x8), X7 and X6. Here, for each
split, the RMSE difference of nested and auto kriging against ordinary kriging (with a day-block bootstrap 95%
interval), and the headline X7 and X6 numbers, then the spread across the five splits.
Run from this folder after the seed runs: python x13_seed_robustness.py
"""

import sys
from pathlib import Path

import pandas as pd

from x11_indus_rescore import rmse_difference

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import load_predictions  # noqa: E402

RESULTS = Path(__file__).parent / "results"
SPLITS = ["", "@seed1", "@seed2", "@seed3", "@seed4"]


def kriging_rows():
    rows = []
    for split in SPLITS:
        ok = load_predictions("kriging_ok" + split)
        for model in ["kriging_nested", "kriging_auto"]:
            other = load_predictions(model + split)
            point, low, high = rmse_difference(other, ok, pd.Series(True, index=other.index))
            rows.append({"split": split.strip("@") or "main", "model": model, "vs": "kriging_ok",
                         "rmse_difference_mm": point, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def x7_rows():
    rows = []
    for split in SPLITS:
        folder = RESULTS / "x7" / split.strip("@") if split else RESULTS / "x7"
        scores = pd.read_csv(folder / "probability_scores.csv")
        pick = scores[(scores.subset == "all") & (scores.threshold_mm == 20)].set_index("method")
        diff = pd.read_csv(folder / "brier_difference_intervals.csv")
        season = diff[(diff.threshold_mm == 20) & (diff.method == "amount_logistic_season")].iloc[0]
        rows.append({"split": split.strip("@") or "main",
                     "brier_skill_20mm_amount_logistic": pick.loc["amount_logistic", "brier_skill"],
                     "auc_20mm_amount_logistic": pick.loc["amount_logistic", "auc"],
                     "brier_skill_20mm_nearest": pick.loc["nearest", "brier_skill"],
                     "season_fit_brier_difference": season.brier_difference,
                     "season_fit_ci_high": season.ci_high})
    return pd.DataFrame(rows)


def x6_rows():
    rows = []
    for split in SPLITS:
        folder = RESULTS / "x6" / split.strip("@") if split else RESULTS / "x6"
        scores = pd.read_csv(folder / "interval_scores.csv")
        for _, r in scores[scores.level == 0.9].iterrows():
            rows.append({"split": split.strip("@") or "main", "method": r.method, "coverage": r.coverage,
                         "coverage_wet": r.coverage_wet, "coverage_heavy20": r.coverage_heavy20,
                         "mean_width_mm": r.mean_width_mm})
    return pd.DataFrame(rows)


def main():
    out = RESULTS / "x13"
    out.mkdir(parents=True, exist_ok=True)
    kriging, x7, x6 = kriging_rows(), x7_rows(), x6_rows()
    kriging.to_csv(out / "kriging_by_split.csv", index=False)
    x7.to_csv(out / "x7_by_split.csv", index=False)
    x6.to_csv(out / "x6_by_split.csv", index=False)
    with pd.option_context("display.width", 200, "display.float_format", "{:.4f}".format):
        print(kriging.to_string(index=False))
        print(kriging.groupby("model").rmse_difference_mm.agg(["mean", "min", "max"]))
        print(x7.to_string(index=False))
        print(x7.drop(columns="split").agg(["mean", "min", "max"]))
        print(x6.groupby("method")[["coverage", "coverage_wet", "coverage_heavy20", "mean_width_mm"]]
              .agg(["mean", "min", "max"]))


if __name__ == "__main__":
    main()
