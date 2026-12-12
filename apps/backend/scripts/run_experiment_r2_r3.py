"""Run R2 (forecast combination) and R3 (error correction). From apps/backend: python -m scripts.run_experiment_r2_r3

Both change the plain forward ridge's forecasts using only what is known at each issue time, so they share one baseline.
The pass rules are in docs/PLAN_ROUND6.md; R2 and R3 are scored and reported separately.
"""

import os
import time
import tomllib
from pathlib import Path

from app.forecast.forecast_postprocessing import error_corrected, mean_with_persistence
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIGS = {i: tomllib.loads((BACKEND_DIR / "experiments" / "configs" / f"{i}.toml").read_text()) for i in ("R2", "R3")}
CONTROL_ERROR_AGE_DAYS = 29          # the error from the target day 30 days before the issue day


def main() -> None:
    started = time.perf_counter()
    config = CONFIGS["R2"]
    run_dir = BACKEND_DIR / "experiments" / "runs" / "R2_R3"
    run_dir.mkdir(parents=True, exist_ok=True)
    years, leads, grid = config["folds"]["test_years"], tuple(config["leads"]["all"]), config["ridge"]["alpha_grid"]
    tables, _ = load_tables(REPO_ROOT / config["dataset"]["file"], tuple(config["leads"]["long"]))
    baseline = cached(run_dir / "forecasts_baseline.csv.gz", lambda: baseline_frame(tables, years, leads, grid))
    experiments = {"R2": {"baseline": baseline, "mean_ridge_persistence": mean_with_persistence(baseline)},
                   "R3": {"baseline": baseline, "error_corrected": error_corrected(baseline),
                          "error_corrected_lag30": error_corrected(baseline, CONTROL_ERROR_AGE_DAYS)}}
    for experiment, frames in experiments.items():
        report_dir = BACKEND_DIR / "experiments" / "reports" / experiment
        report_dir.mkdir(parents=True, exist_ok=True)
        differences, verdict = score(frames, CONFIGS[experiment])
        differences.to_csv(report_dir / "paired_differences.csv", index=False)
        verdict.to_csv(report_dir / "verdict.csv", index=False)
        print(experiment, "\n", verdict.to_string(), "\n", headline_table(differences, CONFIGS[experiment]), flush=True)
    print(f"R2 and R3 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
