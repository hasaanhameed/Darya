"""Run N2: how much skill depends on the assumed WAPDA publication time. From apps/backend: python -m scripts.run_experiment_n2

The WAPDA sheet for day D is assumed out by 08:00 PKT on D+1 (minimum lag 1). If it arrives a day or two later,
every WAPDA input and the last known value shift back. Each lag is scored against its own persistence and against
the lag-1 persistence, which is the forecast a forecaster with timely data would have beaten.
"""

import hashlib
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics
from app.forecast import neural_experiment as ne
from app.forecast.baselines import Persistence, Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame
from app.forecast.extrapolation import PeakWeighted
from app.forecast.panel import build_views, load_panel
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "N2.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "N2"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "N2"
WAPDA_VARIABLES = ("outflow_cfs", "inflow_cfs", "level_ft")


def delay_cost(merged: pd.DataFrame) -> pd.DataFrame:
    """Skill lost by a late sheet: persistence-NSE (against the lag-1 persistence) at lag L minus at lag 1, with a 95% block-bootstrap interval."""
    monsoon = merged[merged["date"].dt.month.isin([7, 8, 9]) & merged["model"].isin(["ridge", "ridge_peak_weighted"])]
    rows = []
    for (model, series, lead, year), block in monsoon.groupby(["model", "series", "lead", "fold_year"]):
        daily = {lag: part.dropna(subset=["base_lag1"]).set_index("date").sort_index() for lag, part in block.groupby("wapda_lag")}
        for lag in (2, 3):
            if 1 not in daily or lag not in daily:
                continue
            timely, late = daily[1].assign(base=daily[1]["base_lag1"]), daily[lag].assign(base=daily[lag]["base_lag1"])
            estimate, low, high = metrics.block_bootstrap_delta(late, timely, metrics.pnse_of_table)
            rows.append({"model": model, "series": series, "group": ne.GROUP_OF[series], "lead": lead, "fold_year": year,
                         "wapda_lag": lag, "skill_change": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    panel = load_panel(dataset)
    alphas = CONFIG["ridge"]["alpha_grid"]
    specs = [ModelSpec("persistence", lambda _: Persistence()), ModelSpec("ridge", lambda a: Ridge(a), alphas),
             ModelSpec("ridge_peak_weighted", lambda a: PeakWeighted(a), alphas)]
    years = CONFIG["folds"]["test_years"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    frames = []
    for lag in CONFIG["sensitivity"]["wapda_minimum_lags"]:
        checkpoint = RUN_DIR / f"forecasts_lag{lag}.csv.gz"  # one checkpoint per lag, so an interrupted run resumes here
        if checkpoint.exists():
            frames.append(pd.read_csv(checkpoint, parse_dates=["date"]))
            print(f"lag {lag} loaded from checkpoint", flush=True)
            continue
        views = build_views(panel, lag_overrides={variable: lag for variable in WAPDA_VARIABLES})
        tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}
        lag_frame = pd.concat([forecast_frame(spec, tables, years) for spec in specs], ignore_index=True).assign(wapda_lag=lag)
        lag_frame.to_csv(checkpoint, index=False)
        frames.append(lag_frame)
        print(f"lag {lag} done at {time.perf_counter() - started:.0f}s", flush=True)
    frame = pd.concat(frames, ignore_index=True).drop(columns=["parameter"])
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)

    scores = pd.concat([score_frame(part.drop(columns=["wapda_lag"]), ne.GROUP_OF).assign(wapda_lag=lag)
                        for lag, part in frame.groupby("wapda_lag")], ignore_index=True)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)

    # skill against the lag-1 persistence, which a forecaster with timely data would have had
    reference = frame[(frame["wapda_lag"] == 1) & (frame["model"] == "persistence")][
        ["date", "series", "lead", "fold_year", "pred"]].rename(columns={"pred": "base_lag1"})
    merged = frame.merge(reference, on=["date", "series", "lead", "fold_year"], how="left")
    monsoon = merged[merged["date"].dt.month.isin([7, 8, 9])]
    rows = []
    for (model, lag, series, lead, year), block in monsoon.groupby(["model", "wapda_lag", "series", "lead", "fold_year"]):
        block = block.dropna(subset=["base_lag1"])
        if len(block) < 10:
            continue
        rows.append({"model": model, "wapda_lag": lag, "series": series, "lead": lead, "fold_year": year,
                     "group": ne.GROUP_OF[series], "n": len(block),
                     "pnse_own_base": metrics.persistence_nse(block["obs"].to_numpy(), block["pred"].to_numpy(), block["base"].to_numpy()),
                     "pnse_vs_lag1_persistence": metrics.persistence_nse(block["obs"].to_numpy(), block["pred"].to_numpy(), block["base_lag1"].to_numpy())})
    detail = pd.DataFrame(rows)
    detail.to_csv(REPORT_DIR / "skill_by_series.csv", index=False)
    summary = (detail.groupby(["model", "group", "lead", "wapda_lag", "fold_year"])[["pnse_own_base", "pnse_vs_lag1_persistence"]]
               .median().reset_index())
    summary.round(3).to_csv(REPORT_DIR / "skill_by_group.csv", index=False)
    show = summary[summary["model"].isin(["ridge", "ridge_peak_weighted", "persistence"])]
    print(show.pivot_table(index=["model", "group", "fold_year", "lead"], columns="wapda_lag",
                           values=["pnse_own_base", "pnse_vs_lag1_persistence"]).round(2).to_string())
    delay_cost(merged).to_csv(REPORT_DIR / "delay_cost_confidence_intervals.csv", index=False)
    for (model, lag, year), part in summary.groupby(["model", "wapda_lag", "fold_year"]):
        log_run("N2", f"{model}_lag{lag}_{year}", {"model": model, "wapda_lag": lag, "fold_year": year},
                {f"pnse_{r.group}_lead{r.lead}": r.pnse_vs_lag1_persistence for r in part.itertuples()}, sha256)
    print(f"N2 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
