"""Run R1: online learning. From apps/backend: python -m scripts.run_experiment_r1

The ridge is refit every 7 days during the test year on every row known by then. Forecasts are saved per variant to
experiments/runs/R1/. The pass rule is in docs/PLAN_ROUND6.md.
"""

import os
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast.online_learning import online_frame
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R1.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R1"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R1"
YEARS, LEADS = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"])
GRID = CONFIG["ridge"]["alpha_grid"]
VARIANTS = {"refit_weekly": {}, "refit_weekly_decay": {"half_life_days": CONFIG["ridge"]["half_life_days"]},
            "refit_weekly_shuffled": {"shuffle_current_year": True}}


def online(tables: dict, options: dict) -> pd.DataFrame:
    return pd.concat([online_frame(table, series, year, lead, GRID, **options)
                      for series, table in tables.items() for year in YEARS for lead in LEADS], ignore_index=True)


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, _ = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    frames = {"baseline": cached(RUN_DIR / "forecasts_baseline.csv.gz", lambda: baseline_frame(tables, YEARS, LEADS, GRID))}
    for name, options in VARIANTS.items():
        frames[name] = cached(RUN_DIR / f"forecasts_{name}.csv.gz", lambda o=options: online(tables, o))
    differences, verdict = score(frames, CONFIG)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdict.to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(verdict.to_string())
    print(headline_table(differences, CONFIG))
    print(f"R1 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
