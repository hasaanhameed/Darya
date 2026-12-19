"""Run R5: kernel ridge and nearest analogues. From apps/backend: python -m scripts.run_experiment_r5

Same inputs as the default ridge. Forecasts go to experiments/runs/R5/. The pass rule is in docs/PLAN_ROUND6.md.
"""

import itertools
import os
import time
import tomllib
from pathlib import Path

from app.forecast.evaluation import ModelSpec
from app.forecast.forward_evaluation import forward_frame
from app.forecast.nonlinear_models import Analogues, RbfKernelRidge
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R5.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R5"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R5"
YEARS, LEADS, GRID = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"]), CONFIG["ridge"]["alpha_grid"]
KERNEL_GRID = list(itertools.product(CONFIG["kernel"]["alpha_grid"], CONFIG["kernel"]["gamma_grid"]))


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, _ = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    frames = {
        "baseline": cached(RUN_DIR / "forecasts_baseline.csv.gz", lambda: baseline_frame(tables, YEARS, LEADS, GRID)),
        "kernel_ridge": cached(RUN_DIR / "forecasts_kernel_ridge.csv.gz",
                               lambda: forward_frame(ModelSpec("kernel_ridge", RbfKernelRidge, KERNEL_GRID), tables, YEARS, LEADS)),
        "analogues": cached(RUN_DIR / "forecasts_analogues.csv.gz",
                            lambda: forward_frame(ModelSpec("analogues", Analogues, [CONFIG["analogues"]["neighbours"]]), tables, YEARS, LEADS)),
    }
    differences, verdict = score(frames, CONFIG)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdict.to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(verdict.to_string())
    print(headline_table(differences, CONFIG))
    print(f"R5 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
