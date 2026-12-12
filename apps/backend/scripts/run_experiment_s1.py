"""Run S1: temperature, snow and degree-day melt features. From apps/backend: python -m scripts.run_experiment_s1

Needs data/derived/openmeteo/era5seamless_daily.csv (python -m scripts.ingest_openmeteo). Each variant's forward forecasts are
saved to experiments/runs/S1/ when done, so an interrupted run resumes. The pass rule is in docs/PLAN_ROUND3.md.
"""

import hashlib
import os
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast import metrics
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.forward_evaluation import forward_frame
from app.forecast.panel import build_views, load_panel
from app.forecast.preregistered_bar import WINDOWS, in_window, passing_cells
from app.forecast.snow_features import (DEGREE_DAY_NAMES, FEATURE_NAMES, add_long_leads, calendar_harmonics,
                                        catchment_features, issue_day_features)
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "S1.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "S1"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "S1"
YEARS, LEADS = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"])
BAR = CONFIG["bar"]
VARIANTS = ["baseline", "snow", "temperature_only", "placebo", "calendar"]


def variant_tables(views, features) -> dict[str, dict[str, pd.DataFrame]]:
    """For every variant, one table per target series: the baseline columns plus the variant's extra inputs."""
    tables = {name: {} for name in VARIANTS}
    for target in TARGETS:
        base = add_long_leads(build_table(views, target, DEFAULT_GROUPS), views[target.variable].observed, target.node_id, tuple(CONFIG["leads"]["long"]))
        days = base.index
        extras = {"baseline": None,
                  "snow": issue_day_features(features, target.node_id, days, FEATURE_NAMES),
                  "temperature_only": issue_day_features(features, target.node_id, days, DEGREE_DAY_NAMES),
                  "placebo": issue_day_features(features, target.node_id, days, FEATURE_NAMES, placebo=True),
                  "calendar": calendar_harmonics(days)}
        for name, extra in extras.items():
            tables[name][target.key] = base if extra is None else pd.concat([base, extra], axis=1)
    return tables


def forecasts(name: str, tables) -> pd.DataFrame:
    path = RUN_DIR / f"forecasts_{name}.csv.gz"
    if path.exists():
        print(f"{name}: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    started = time.perf_counter()
    frame = forward_frame(ModelSpec(name, lambda a: Ridge(a), CONFIG["ridge"]["alpha_grid"]), tables, YEARS, LEADS)
    frame.drop(columns=["parameter"]).to_csv(path, index=False)
    print(f"{name}: done in {time.perf_counter() - started:.0f}s", flush=True)
    return frame


def paired_differences(frames: dict[str, pd.DataFrame], variant: str) -> pd.DataFrame:
    """Persistence-NSE of `variant` minus the baseline, per series, lead, year and window, with a 95% block-bootstrap interval."""
    rows = []
    for window in WINDOWS:
        parts = {name: frame[in_window(frame["date"], window)] for name, frame in frames.items() if name in ("baseline", variant)}
        for (series, lead, year), block in parts[variant].groupby(["series", "lead", "fold_year"]):
            reference = parts["baseline"][(parts["baseline"]["series"] == series) & (parts["baseline"]["lead"] == lead)
                                          & (parts["baseline"]["fold_year"] == year)]
            if len(block) < 20 or len(reference) < 20:
                continue
            estimate, low, high = metrics.block_bootstrap_delta(block.set_index("date").sort_index(), reference.set_index("date").sort_index(),
                                                               metrics.pnse_of_table, block_days=CONFIG["bootstrap"]["block_days"],
                                                               resamples=CONFIG["bootstrap"]["resamples"])
            rows.append({"variant": variant, "window": window, "series": series, "lead": lead, "fold_year": year, "n": len(block),
                         "difference": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def headline(differences: pd.DataFrame, variant: str) -> pd.DataFrame:
    cells = differences[(differences["variant"] == variant) & (differences["window"] == BAR["window"])
                        & differences["series"].isin(BAR["headline_series"]) & differences["lead"].isin(BAR["headline_leads"])]
    return cells


def mechanism_check(differences: pd.DataFrame, cells: list[tuple[str, int]]) -> dict:
    """Early melt at least as large as July to September, and lead 14 at least as large as lead 3, in a majority of the passing cells."""
    snow = differences[differences["variant"] == "snow"]
    mean_of = lambda window, series, lead: snow[(snow["window"] == window) & (snow["series"] == series) & (snow["lead"] == lead)]["difference"].mean()
    early = [mean_of("early_melt", s, l) >= mean_of("jul_sep", s, l) for s, l in cells]
    longer = [mean_of("may_sep", s, 14) >= mean_of("may_sep", s, 3) for s, _ in cells]
    return {"early_melt_majority": bool(cells) and sum(early) > len(cells) / 2, "lead14_majority": bool(cells) and sum(longer) > len(cells) / 2}


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    weather = pd.read_csv(REPO_ROOT / CONFIG["dataset"]["weather"], parse_dates=["date"])
    tables = variant_tables(build_views(load_panel(dataset)), catchment_features(weather))
    frames = {name: forecasts(name, tables[name]) for name in VARIANTS}
    differences = pd.concat([paired_differences(frames, v) for v in VARIANTS[1:]], ignore_index=True)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)

    verdict = {}
    for variant in VARIANTS[1:]:
        verdict[variant] = passing_cells(headline(differences, variant), BAR["min_difference"])
    print("cells meeting the bar (of 6):", {k: v for k, v in verdict.items()}, flush=True)
    mechanism = mechanism_check(differences, verdict["snow"])
    summary = pd.DataFrame([{"variant": v, "cells_passing": len(c), "cells": str(c)} for v, c in verdict.items()])
    summary["bar_u"] = (summary["variant"] == "snow") & (summary["cells_passing"] >= BAR["min_cells"])
    summary["placebo_passes_bar"] = len(verdict["placebo"]) >= BAR["min_cells"]
    summary["calendar_passes_bar"] = len(verdict["calendar"]) >= BAR["min_cells"]
    summary.assign(**mechanism).to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(summary.assign(**mechanism).to_string(), flush=True)
    show = differences[(differences["variant"] == "snow") & differences["series"].isin(BAR["headline_series"])]
    print(show.pivot_table(index=["series", "lead", "window"], columns="fold_year", values=["difference", "ci_low"]).round(3).to_string())
    for (variant, year), part in differences[differences["window"] == BAR["window"]].groupby(["variant", "fold_year"]):
        log_run("S1", f"{variant}_{year}", {"variant": variant, "fold_year": year},
                {f"dpnse_{r.series}_lead{r.lead}": r.difference for r in part.itertuples()}, sha256)
    print(f"S1 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
