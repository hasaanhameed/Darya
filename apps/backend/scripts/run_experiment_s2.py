"""Run S2: archived ECMWF rain forecasts with perfect-prognosis training. From apps/backend: python -m scripts.run_experiment_s2

The ridge is fitted on ERA5 rain of the target day (years before the test year) and, in the test year, is given the ECMWF
IFS forecast of that day. Controls: the same ERA5 rain in the test year (oracle), the forecast shifted by 30 days, and
day-of-year mean rain. Each variant's forecasts are saved to experiments/runs/S2/. The pass rule is in docs/PLAN_ROUND3.md.
"""

import hashlib
import os
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.forecast_rain import catchment_rain, day_of_year_mean, rain_inputs
from app.forecast.forward_evaluation import forward_frame
from app.forecast.paired_scores import paired_differences
from app.forecast.panel import build_views, load_panel
from app.forecast.preregistered_bar import passing_cells
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "S2.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "S2"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "S2"
YEARS, LEADS = CONFIG["folds"]["test_years"], CONFIG["leads"]["all"]
BAR = CONFIG["bar"]
VARIANTS = ["baseline", "forecast", "oracle", "shuffled_forecast", "climatology"]


def test_rain(variant: str, reanalysis: pd.Series, forecast: pd.Series, year: int) -> pd.Series:
    """The daily rain series the model is given in the test year."""
    return {"forecast": forecast, "oracle": reanalysis, "shuffled_forecast": forecast.shift(30),
            "climatology": day_of_year_mean(reanalysis, year)}[variant]


def tables_for(variant: str, base_tables: dict, reanalysis_daily, forecast_daily, year: int, lead: int) -> dict:
    """One table per series: the baseline columns, plus (unless baseline) ERA5 rain before the test year and the variant's rain in it."""
    tables = {}
    for target in TARGETS:
        base = base_tables[target.key]
        if variant == "baseline":
            tables[target.key] = base
            continue
        node = target.node_id
        reanalysis = catchment_rain(reanalysis_daily, node, "rain_mm")
        forecast = catchment_rain(forecast_daily, node, f"rain_forecast_day{lead}_mm")
        train = rain_inputs(reanalysis, base.index, lead)
        test = rain_inputs(test_rain(variant, reanalysis, forecast, year), base.index, lead)
        features = train.where(pd.Series(base.index.year < year, index=base.index), test, axis=0)
        tables[target.key] = pd.concat([base, features], axis=1)
    return tables


def forecasts(variant: str, base_tables, reanalysis_daily, forecast_daily) -> pd.DataFrame:
    path = RUN_DIR / f"forecasts_{variant}.csv.gz"
    if path.exists():
        print(f"{variant}: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    started = time.perf_counter()
    parts = []
    for year in YEARS:
        for lead in LEADS:
            tables = tables_for(variant, base_tables, reanalysis_daily, forecast_daily, year, lead)
            spec = ModelSpec(variant, lambda a: Ridge(a), CONFIG["ridge"]["alpha_grid"])
            parts.append(forward_frame(spec, tables, [year], (lead,)))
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
    reanalysis_daily = pd.read_csv(REPO_ROOT / CONFIG["dataset"]["reanalysis"], parse_dates=["date"])
    forecast_daily = pd.read_csv(REPO_ROOT / CONFIG["dataset"]["forecast"], parse_dates=["date"])
    views = build_views(load_panel(dataset))
    base_tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}
    frames = {v: forecasts(v, base_tables, reanalysis_daily, forecast_daily) for v in VARIANTS}
    windows = [BAR["window"]]
    differences = pd.concat([paired_differences(frames, v, windows, CONFIG["bootstrap"]["block_days"], CONFIG["bootstrap"]["resamples"])
                             for v in VARIANTS[1:]], ignore_index=True)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)

    headline = differences[differences["series"].isin(BAR["headline_series"]) & differences["lead"].isin(BAR["headline_leads"])]
    verdict = {v: passing_cells(headline[headline["variant"] == v], BAR["min_difference"]) for v in VARIANTS[1:]}
    print("cells meeting the bar (of 6):", verdict, flush=True)
    summary = pd.DataFrame([{"variant": v, "cells_passing": len(c), "cells": str(c)} for v, c in verdict.items()])
    summary["bar_u_if_forecast"] = summary["cells_passing"] >= BAR["min_cells"]
    summary.to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(summary.to_string(), flush=True)
    show = differences[differences["series"].isin(BAR["headline_series"])]
    print(show.pivot_table(index=["series", "lead", "variant"], columns="fold_year", values=["difference", "ci_low"]).round(3).to_string())
    for (variant, year), part in differences.groupby(["variant", "fold_year"]):
        log_run("S2", f"{variant}_{year}", {"variant": variant, "fold_year": year},
                {f"dpnse_{r.series}_lead{r.lead}": r.difference for r in part.itertuples()}, sha256)
    print(f"S2 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
