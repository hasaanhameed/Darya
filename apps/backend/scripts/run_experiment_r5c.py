"""Run R5C: kernel ridge against ridge on 2024 (forward in time) and 2022 (cross-validated).

From apps/backend: python -m scripts.run_experiment_r5c. Pass rule: docs/PLAN_ROUND6.md, amendment 1.
"""

import itertools
import os
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame
from app.forecast.forward_evaluation import forward_frame
from app.forecast.nonlinear_models import RbfKernelRidge
from app.forecast.paired_scores import paired_differences
from app.forecast.preregistered_bar import grid_verdict
from app.forecast.round6_scoring import cached, load_tables

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R5C.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R5C"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R5C"
LEADS = tuple(CONFIG["leads"]["all"])
BAR = CONFIG["bar"]
SPECS = {"baseline": ModelSpec("baseline", lambda a: Ridge(a), CONFIG["ridge"]["alpha_grid"]),
         "kernel_ridge": ModelSpec("kernel_ridge", RbfKernelRidge,
                                   list(itertools.product(CONFIG["kernel"]["alpha_grid"], CONFIG["kernel"]["gamma_grid"])))}


def both_checks(spec: ModelSpec, tables: dict) -> pd.DataFrame:
    """2024 forward in time and 2022 cross-validated, in one frame (fold_year tells them apart)."""
    forward = forward_frame(spec, tables, [CONFIG["checks"]["forward_year"]], LEADS)
    cross_validated = forecast_frame(spec, tables, [CONFIG["checks"]["cross_validated_year"]], LEADS)
    return pd.concat([forward, cross_validated], ignore_index=True)


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, _ = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    frames = {name: cached(RUN_DIR / f"forecasts_{name}.csv.gz", lambda s=spec: both_checks(s, tables)) for name, spec in SPECS.items()}
    differences = paired_differences(frames, "kernel_ridge", [BAR["window"], "all_year"], CONFIG["bootstrap"]["block_days"],
                                     CONFIG["bootstrap"]["resamples"])
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    years = (CONFIG["checks"]["cross_validated_year"], CONFIG["checks"]["forward_year"])
    named = [tuple(cell) for cell in BAR["cells"]]
    minimum = {int(lead): value for lead, value in BAR["min_difference_by_lead"].items()}
    verdict = grid_verdict(differences, sorted({s for s, _ in named}), minimum, BAR["window"], years)
    passing = [c for c in verdict["passing"] if c in named]
    worse_in_either = [c for c in named
                       if (differences[(differences["window"] == BAR["window"]) & (differences["series"] == c[0]) & (differences["lead"] == c[1])]["ci_high"] < 0).any()]
    confirmed = len(passing) >= BAR["min_cells"] and not worse_in_either
    pd.DataFrame([{"cells_passing": len(passing), "passing": str(passing), "worse_in_either_check": str(worse_in_either),
                   "confirmed": confirmed}]).to_csv(REPORT_DIR / "verdict.csv", index=False)
    shown = differences[(differences["window"] == BAR["window"])]
    shown = shown[[ (s, l) in named for s, l in zip(shown["series"], shown["lead"])]]
    print(shown[["series", "lead", "fold_year", "n", "difference", "ci_low", "ci_high"]].round(3).to_string())
    print("passing:", passing, "worse:", worse_in_either, "confirmed:", confirmed)
    print(f"R5C finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
