"""Shared steps of the Round 6 runners (docs/PLAN_ROUND6.md): build the tables, score variants against the plain ridge."""

from pathlib import Path

import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.forward_evaluation import forward_frame
from app.forecast.paired_scores import paired_differences
from app.forecast.panel import build_views, load_panel
from app.forecast.preregistered_bar import grid_verdict
from app.forecast.snow_features import add_long_leads
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS


def load_tables(dataset: Path, long_leads: tuple[int, ...]) -> tuple[dict, pd.DataFrame]:
    """One default ridge table per target series (with the long-lead targets), and the panel."""
    panel = load_panel(dataset)
    views = build_views(panel)
    tables = {t.key: add_long_leads(build_table(views, t, DEFAULT_GROUPS), views[t.variable].observed, t.node_id, long_leads)
              for t in TARGETS}
    return tables, panel


def cached(path: Path, make) -> pd.DataFrame:
    """Read a forecast frame from its checkpoint, or make it and save it."""
    if path.exists():
        print(f"{path.stem}: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    frame = make()
    frame.drop(columns=[c for c in ("parameter", "model") if c in frame.columns]).to_csv(path, index=False)
    print(f"{path.stem}: done", flush=True)
    return frame


def baseline_frame(tables: dict, years: list[int], leads: tuple[int, ...], alpha_grid: list[float]) -> pd.DataFrame:
    return forward_frame(ModelSpec("baseline", lambda a: Ridge(a), alpha_grid), tables, years, leads)


def score(frames: dict[str, pd.DataFrame], config: dict, reference: str = "baseline") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Paired differences of every variant against `reference`, and one verdict row per variant on the experiment's grid."""
    bar = config["bar"]
    windows = [bar["window"], "all_year"]
    block, resamples = config["bootstrap"]["block_days"], config["bootstrap"]["resamples"]
    variants = [v for v in frames if v != reference]
    differences = pd.concat([paired_differences(frames, v, windows, block, resamples, reference=reference) for v in variants],
                            ignore_index=True)
    minimum = {int(lead): value for lead, value in bar["min_difference_by_lead"].items()}
    rows = []
    for variant in variants:
        verdict = grid_verdict(differences[differences["variant"] == variant], bar["series"], minimum, bar["window"])
        rows.append({"variant": variant, "cells_passing": len(verdict["passing"]), "passing": str(verdict["passing"]),
                     "clearly_worse": str(verdict["clearly_worse"]), "meets_bar_u": len(verdict["passing"]) >= bar["min_cells"]})
    return differences, pd.DataFrame(rows)


def headline_table(differences: pd.DataFrame, config: dict) -> str:
    bar = config["bar"]
    shown = differences[(differences["window"] == bar["window"]) & differences["series"].isin(bar["series"])]
    return shown.pivot_table(index=["series", "lead", "variant"], columns="fold_year", values=["difference", "ci_low"]).round(3).to_string()
