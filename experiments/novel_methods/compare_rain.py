"""Paired comparison of two saved rain virtual-gauge models on exactly the same test rows.

Reports overall metrics for both and a bootstrap 95% interval for the RMSE difference. The bootstrap resamples
whole days (all stations on a day move together), because errors on the same day are correlated.

Run: python compare_rain.py <candidate> <baseline> [<candidate2> <baseline2> ...]
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import load_predictions  # noqa: E402
from rain_metrics import score  # noqa: E402

N_BOOT = 1000
SEED = 0


def paired(candidate: str, baseline: str) -> dict:
    a = load_predictions(candidate)
    b = load_predictions(baseline)
    merged = a.merge(b, on=["date", "station_id"], suffixes=("_a", "_b"))
    assert len(merged) == len(a) == len(b), "models are not scored on the same rows"
    sq_a = (merged["pred_mm_a"] - merged["obs_mm_a"]) ** 2
    sq_b = (merged["pred_mm_b"] - merged["obs_mm_b"]) ** 2
    per_day = pd.DataFrame({"date": merged["date"], "a": sq_a, "b": sq_b}).groupby("date").agg(["sum", "size"])
    sum_a, sum_b, count = per_day[("a", "sum")].to_numpy(), per_day[("b", "sum")].to_numpy(), per_day[("a", "size")].to_numpy()
    rng = np.random.default_rng(SEED)
    diffs = []
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(count), len(count))
        n = count[pick].sum()
        diffs.append(np.sqrt(sum_a[pick].sum() / n) - np.sqrt(sum_b[pick].sum() / n))
    score_a = score(a)
    score_b = score(b)
    monsoon = merged["date"].dt.month.isin([6, 7, 8, 9])
    return {"candidate": candidate, "baseline": baseline,
            "rmse_candidate": score_a["rmse_mm"], "rmse_baseline": score_b["rmse_mm"],
            "rmse_diff": score_a["rmse_mm"] - score_b["rmse_mm"],
            "diff_ci_low": np.quantile(diffs, 0.025), "diff_ci_high": np.quantile(diffs, 0.975),
            "r_candidate": score_a["r"], "r_baseline": score_b["r"],
            "heavy20_csi_candidate": score_a["heavy20_csi"], "heavy20_csi_baseline": score_b["heavy20_csi"],
            "kge_candidate": score_a["kge"], "kge_baseline": score_b["kge"],
            "monsoon_rmse_candidate": np.sqrt(sq_a[monsoon].mean()), "monsoon_rmse_baseline": np.sqrt(sq_b[monsoon].mean())}


def main():
    names = sys.argv[1:]
    rows = [paired(names[i], names[i + 1]) for i in range(0, len(names), 2)]
    table = pd.DataFrame(rows)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.3f}".format):
        print(table.T.to_string())
    return table


if __name__ == "__main__":
    main()
