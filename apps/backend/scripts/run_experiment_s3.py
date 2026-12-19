"""Run S3: a ridge pulled toward a GloFAS-trained prior. From apps/backend: python -m scripts.run_experiment_s3

The prior is fitted on GloFAS 2015 to 2021 (before the gauge record). Each variant's forward forecasts are saved to
experiments/runs/S3/ when done. The pass rule is in docs/PLAN_ROUND4.md.
"""

import hashlib
import os
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.forward_evaluation import forward_frame
from app.forecast.glofas_prior import DAY_OF_YEAR_COLUMNS, PriorRidge, fit_prior, glofas_world_table
from app.forecast.paired_scores import paired_differences
from app.forecast.panel import build_views, load_panel
from app.forecast.preregistered_bar import passing_cells
from app.forecast.snow_features import add_long_leads, calendar_harmonics
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "S3.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "S3"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "S3"
YEARS, LEADS = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"])
GRID = CONFIG["ridge"]["alpha_grid"]
BAR = CONFIG["bar"]
VARIANTS = ["baseline", "prior", "prior_calendar_only", "prior_dynamics_only", "prior_only", "calendar"]


def prior_for(variant: str, world: pd.DataFrame, lead: int) -> pd.Series:
    """The prior weights of a variant; the control priors are fitted on part of the columns only."""
    flows = [c for c in world.columns if c.endswith("_cfs")]
    if variant == "prior_calendar_only":
        world = world[DAY_OF_YEAR_COLUMNS + flows]
    elif variant == "prior_dynamics_only":
        world = world.drop(columns=DAY_OF_YEAR_COLUMNS)
    return fit_prior(world, lead, GRID)


def forecasts(variant: str, base_tables: dict, discharge: pd.DataFrame) -> pd.DataFrame:
    path = RUN_DIR / f"forecasts_{variant}.csv.gz"
    if path.exists():
        print(f"{variant}: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    started = time.perf_counter()
    parts = []
    for target in TARGETS:
        table = base_tables[target.key]
        if variant == "calendar":
            table = pd.concat([table, calendar_harmonics(table.index)], axis=1)
        world = glofas_world_table(discharge, target, LEADS)
        for lead in LEADS:
            if variant in ("baseline", "calendar"):
                spec = ModelSpec(variant, lambda a: Ridge(a), GRID)
            else:
                prior = prior_for("prior" if variant == "prior_only" else variant, world, lead)
                grid = [CONFIG["ridge"]["prior_only_alpha"]] if variant == "prior_only" else GRID
                spec = ModelSpec(variant, lambda a, p=prior: PriorRidge(a, p), grid)
            parts.append(forward_frame(spec, {target.key: table}, YEARS, (lead,)))
    frame = pd.concat(parts, ignore_index=True)
    frame.drop(columns=["parameter"]).to_csv(path, index=False)
    print(f"{variant}: done in {time.perf_counter() - started:.0f}s", flush=True)
    return frame


def mechanism_and_damage(differences: pd.DataFrame, passing: list[tuple[str, int]]) -> dict:
    """H5: in a majority of passing cells the gain is larger in 2025 than 2026. Damage: any short-lead headline cell clearly below 0 in both years."""
    prior = differences[(differences["variant"] == "prior") & (differences["window"] == BAR["window"])]
    larger_in_2025 = [prior[(prior["series"] == s) & (prior["lead"] == l) & (prior["fold_year"] == 2025)]["difference"].iloc[0]
                      > prior[(prior["series"] == s) & (prior["lead"] == l) & (prior["fold_year"] == 2026)]["difference"].iloc[0] for s, l in passing]
    short = prior[prior["series"].isin(BAR["headline_series"]) & prior["lead"].isin([1, 2, 3])]
    damaged = short.groupby(["series", "lead"])["ci_high"].apply(lambda x: bool((x < 0).all()))
    return {"gain_larger_in_2025": bool(passing) and sum(larger_in_2025) > len(passing) / 2, "short_lead_damage_cells": int(damaged.sum())}


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    panel = load_panel(dataset)
    views = build_views(panel)
    base_tables = {t.key: add_long_leads(build_table(views, t, DEFAULT_GROUPS), views[t.variable].observed, t.node_id, tuple(CONFIG["leads"]["long"]))
                   for t in TARGETS}
    frames = {v: forecasts(v, base_tables, panel["discharge_m3s"]) for v in VARIANTS}
    windows = [BAR["window"], "all_year"]
    differences = pd.concat([paired_differences(frames, v, windows, CONFIG["bootstrap"]["block_days"], CONFIG["bootstrap"]["resamples"])
                             for v in VARIANTS[1:]], ignore_index=True)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)

    headline = differences[(differences["window"] == BAR["window"]) & differences["series"].isin(BAR["headline_series"])
                           & differences["lead"].isin(BAR["headline_leads"])]
    verdict = {v: passing_cells(headline[headline["variant"] == v], BAR["min_difference"]) for v in VARIANTS[1:]}
    extra = mechanism_and_damage(differences, verdict["prior"])
    summary = pd.DataFrame([{"variant": v, "cells_passing": len(c), "cells": str(c)} for v, c in verdict.items()])
    summary["bar_u"] = (summary["variant"] == "prior") & (summary["cells_passing"] >= BAR["min_cells"])
    summary["bar_n"] = summary["bar_u"] & (len(verdict["prior_calendar_only"]) < BAR["min_cells"]) & (len(verdict["calendar"]) < BAR["min_cells"]) \
        & extra["gain_larger_in_2025"] & (extra["short_lead_damage_cells"] == 0)
    summary.assign(**extra).to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(summary.assign(**extra).to_string(), flush=True)
    show = differences[(differences["window"] == BAR["window"]) & differences["series"].isin(BAR["headline_series"]) & differences["variant"].isin(["prior", "prior_calendar_only", "calendar"])]
    print(show.pivot_table(index=["series", "lead", "variant"], columns="fold_year", values=["difference", "ci_low"]).round(3).to_string())
    for (variant, year), part in differences[differences["window"] == BAR["window"]].groupby(["variant", "fold_year"]):
        log_run("S3", f"{variant}_{year}", {"variant": variant, "fold_year": year},
                {f"dpnse_{r.series}_lead{r.lead}": r.difference for r in part.itertuples()}, sha256)
    print(f"S3 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
