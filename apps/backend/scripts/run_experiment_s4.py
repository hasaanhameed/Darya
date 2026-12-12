"""Run S4: one seasonal-change column from GloFAS years. From apps/backend: python -m scripts.run_experiment_s4

The column is the mean log change over the lead for the same day of year, from GloFAS 2015 to 2021 (clim_glofas) or from
gauge years before the test year (clim_gauge). Each variant's forecasts are saved to experiments/runs/S4/. Pass rule: docs/PLAN_ROUND5.md.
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
from app.forecast.glofas_prior import glofas_world_table
from app.forecast.paired_scores import paired_differences
from app.forecast.panel import build_views, load_panel
from app.forecast.preregistered_bar import passing_cells
from app.forecast.seasonal_change import PLACEBO_SHIFT_DAYS, seasonal_change_column, seasonal_change_curve
from app.forecast.snow_features import add_long_leads, calendar_harmonics
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "S4.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "S4"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "S4"
YEARS, LEADS = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"])
GRID = CONFIG["ridge"]["alpha_grid"]
BAR = CONFIG["bar"]
VARIANTS = ["baseline", "clim_glofas", "clim_gauge", "placebo", "calendar"]


def table_for(variant: str, base: pd.DataFrame, world: pd.DataFrame, year: int, lead: int) -> pd.DataFrame:
    """The baseline table plus the variant's extra columns for one test year and lead."""
    if variant == "baseline":
        return base
    if variant == "calendar":
        return pd.concat([base, calendar_harmonics(base.index)], axis=1)
    if variant == "clim_gauge":
        cut_off = pd.Timestamp(year=year, month=1, day=1) - pd.Timedelta(days=CONFIG["folds"]["purge_days"])
        curve = seasonal_change_curve(base, lead, cut_off)
        return base.assign(seasonal_change_log=seasonal_change_column(curve, base.index))
    curve = seasonal_change_curve(world, lead)
    shift = PLACEBO_SHIFT_DAYS if variant == "placebo" else 0
    return base.assign(seasonal_change_log=seasonal_change_column(curve, base.index, shift))


def forecasts(variant: str, base_tables: dict, worlds: dict) -> pd.DataFrame:
    path = RUN_DIR / f"forecasts_{variant}.csv.gz"
    if path.exists():
        print(f"{variant}: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    started = time.perf_counter()
    parts = []
    for target in TARGETS:
        for year in YEARS:
            for lead in LEADS:
                table = table_for(variant, base_tables[target.key], worlds[target.key], year, lead)
                parts.append(forward_frame(ModelSpec(variant, lambda a: Ridge(a), GRID), {target.key: table}, [year], (lead,)))
    frame = pd.concat(parts, ignore_index=True)
    frame.drop(columns=["parameter"]).to_csv(path, index=False)
    print(f"{variant}: done in {time.perf_counter() - started:.0f}s", flush=True)
    return frame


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
    worlds = {t.key: glofas_world_table(panel["discharge_m3s"], t, LEADS) for t in TARGETS}
    frames = {v: forecasts(v, base_tables, worlds) for v in VARIANTS}
    windows = [BAR["window"], "all_year"]
    block, resamples = CONFIG["bootstrap"]["block_days"], CONFIG["bootstrap"]["resamples"]
    differences = pd.concat([paired_differences(frames, v, windows, block, resamples) for v in VARIANTS[1:]], ignore_index=True)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    against_gauge = paired_differences(frames, "clim_glofas", [BAR["window"]], block, resamples, reference="clim_gauge")
    against_gauge.to_csv(REPORT_DIR / "glofas_vs_gauge_climatology.csv", index=False)

    in_window = differences[differences["window"] == BAR["window"]]
    headline = in_window[in_window["series"].isin(BAR["headline_series"]) & in_window["lead"].isin(BAR["headline_leads"])]
    verdict = {v: passing_cells(headline[headline["variant"] == v], BAR["min_difference"]) for v in VARIANTS[1:]}
    passing = verdict["clim_glofas"]
    gauge_2025 = against_gauge[against_gauge["fold_year"] == 2025].set_index(["series", "lead"])["difference"]
    glofas_at_least_gauge = [bool(gauge_2025.get(cell, float("nan")) >= 0) for cell in passing]
    short = in_window[(in_window["variant"] == "clim_glofas") & in_window["series"].isin(BAR["headline_series"]) & in_window["lead"].isin([1, 2, 3])]
    damage = int(short.groupby(["series", "lead"])["ci_high"].apply(lambda x: bool((x < 0).all())).sum())
    bar_u = len(passing) >= BAR["min_cells"]
    bar_n = bar_u and len(verdict["placebo"]) < BAR["min_cells"] and len(verdict["calendar"]) < BAR["min_cells"] \
        and sum(glofas_at_least_gauge) > len(passing) / 2 and damage == 0
    summary = pd.DataFrame([{"variant": v, "cells_passing": len(c), "cells": str(c)} for v, c in verdict.items()])
    summary["bar_u"], summary["bar_n"], summary["short_lead_damage_cells"] = bar_u, bar_n, damage
    summary.to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(summary.to_string(), flush=True)
    show = in_window[in_window["series"].isin(BAR["headline_series"]) & in_window["lead"].isin([3, 7, 14])]
    print(show.pivot_table(index=["series", "lead", "variant"], columns="fold_year", values=["difference", "ci_low"]).round(3).to_string())
    print(against_gauge.pivot_table(index=["series", "lead"], columns="fold_year", values="difference").round(3).to_string())
    for (variant, year), part in in_window.groupby(["variant", "fold_year"]):
        log_run("S4", f"{variant}_{year}", {"variant": variant, "fold_year": year},
                {f"dpnse_{r.series}_lead{r.lead}": r.difference for r in part.itertuples()}, sha256)
    print(f"S4 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
