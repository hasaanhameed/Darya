"""Run R6: the full-pool switch for Tarbela and Mangla outflow. From apps/backend: python -m scripts.run_experiment_r6

The margin is chosen per dam on 2024 (forward forecasts), then applied to 2025 and 2026. Pass rule: docs/PLAN_ROUND6.md.
"""

import os
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast.full_pool_rule import FULL_LEVEL_FT, switch_near_full
from app.forecast.preregistered_bar import in_window
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R6.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R6"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R6"
YEARS, CHOICE_YEAR = CONFIG["folds"]["test_years"], CONFIG["folds"]["choice_year"]
LEADS, GRID = tuple(CONFIG["leads"]["all"]), CONFIG["ridge"]["alpha_grid"]
SERIES = ["tarbela_outflow", "mangla_outflow", "tarbela_inflow", "mangla_inflow"]


def switched(ridge: pd.DataFrame, tables: dict, dam: str, margin_ft: float, rng=None) -> pd.DataFrame:
    outflow, inflow = ridge[ridge["series"] == f"{dam}_outflow"], ridge[ridge["series"] == f"{dam}_inflow"]
    return switch_near_full(outflow, inflow, tables[f"{dam}_outflow"]["level_ft_lag1"], FULL_LEVEL_FT[dam], margin_ft, rng)


def chosen_margin(ridge: pd.DataFrame, tables: dict, dam: str) -> float:
    """The margin with the lowest squared error on the choice year, July to September."""
    errors = {}
    for margin in CONFIG["rule"]["margins_ft"]:
        frame = switched(ridge[ridge["fold_year"] == CHOICE_YEAR], tables, dam, margin)
        frame = frame[in_window(frame["date"], CONFIG["bar"]["window"])]
        errors[margin] = float(np.sum((frame["obs"] - frame["pred"]) ** 2))
    return min(errors, key=errors.get)


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, _ = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    chosen = {s: tables[s] for s in SERIES}
    ridge = cached(RUN_DIR / "forecasts_ridge.csv.gz", lambda: baseline_frame(chosen, [CHOICE_YEAR] + YEARS, LEADS, GRID))
    margins = {dam: chosen_margin(ridge, tables, dam) for dam in FULL_LEVEL_FT}
    print("margins chosen on", CHOICE_YEAR, margins, flush=True)
    test = ridge[ridge["fold_year"].isin(YEARS)]
    outflows = test[test["series"].str.endswith("_outflow")]
    rng = np.random.default_rng(0)
    frames = {"baseline": outflows,
              "full_pool_switch": pd.concat([switched(test, tables, dam, m) for dam, m in margins.items()], ignore_index=True),
              "random_switch": pd.concat([switched(test, tables, dam, m, rng) for dam, m in margins.items()], ignore_index=True)}
    differences, verdict = score(frames, CONFIG)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdict.assign(margins=str(margins)).to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(verdict.to_string())
    print(headline_table(differences, CONFIG))
    print(f"R6 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
