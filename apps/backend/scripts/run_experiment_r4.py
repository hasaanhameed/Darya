"""Run R4: transfer across series. From apps/backend: python -m scripts.run_experiment_r4

One ridge pooled over all 7 series on shared scale-free inputs, per-series ridges pulled toward it, and per-series ridges
on the same inputs (control). Forecasts go to experiments/runs/R4/. The pass rule is in docs/PLAN_ROUND6.md.
"""

import os
import time
import tomllib
from pathlib import Path

from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.forward_evaluation import forward_frame
from app.forecast.pooled_ridge import pooled_frame, shared_table
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R4.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R4"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R4"
YEARS, LEADS, GRID = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"]), CONFIG["ridge"]["alpha_grid"]


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, _ = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    shared = {series: shared_table(table) for series, table in tables.items()}
    frames = {
        "baseline": cached(RUN_DIR / "forecasts_baseline.csv.gz", lambda: baseline_frame(tables, YEARS, LEADS, GRID)),
        "pooled": cached(RUN_DIR / "forecasts_pooled.csv.gz", lambda: pooled_frame(shared, YEARS, LEADS, GRID)),
        "partial_pooling": cached(RUN_DIR / "forecasts_partial_pooling.csv.gz", lambda: pooled_frame(shared, YEARS, LEADS, GRID, partial=True)),
        "own_shared_inputs": cached(RUN_DIR / "forecasts_own_shared_inputs.csv.gz",
                                    lambda: forward_frame(ModelSpec("own", lambda a: Ridge(a), GRID), shared, YEARS, LEADS)),
    }
    differences, verdict = score(frames, CONFIG)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdict.to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(verdict.to_string())
    print(headline_table(differences, CONFIG))
    other = differences[(differences["window"] == "may_sep") & ~differences["series"].isin(CONFIG["bar"]["series"])]
    print(other.pivot_table(index=["series", "lead"], columns=["variant", "fold_year"], values="difference").round(2).to_string())
    print(f"R4 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
