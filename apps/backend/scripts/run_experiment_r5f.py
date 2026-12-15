"""Run R5F: R5's kernel ridge against ridge on the FFC daily flows (19 nodes, 9 flood seasons).

Do R5C's confirmed cells (Chashma outflow lead 1, Tarbela outflow leads 3 and 7) hold on FFC seasons, six of which
no experiment has seen? And does kernel ridge help at the 13 nodes that had no measured flow before?
Pass rule: experiments/configs/R5F.toml (written before the run).

First run python experiments/virtual_sensors/extract_ffc_flows.py (from the repo root), then, from apps/backend:
    python -m scripts.run_experiment_r5f
"""

import hashlib
import itertools
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast import metrics
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.ffc_panel import load_ffc_panel
from app.forecast.nonlinear_models import RbfKernelRidge
from app.forecast.paired_scores import paired_differences
from app.forecast.panel import build_views
from app.forecast.round6_scoring import cached
from app.forecast.season_evaluation import season_frame
from app.forecast.snow_features import add_long_leads
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS, Target

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R5F.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R5F"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R5F"
SEASONS = CONFIG["folds"]["seasons"]
LEADS = CONFIG["leads"]["all"]
SPECS = {"baseline": ModelSpec("baseline", lambda a: Ridge(a), CONFIG["ridge"]["alpha_grid"]),
         "kernel_ridge": ModelSpec("kernel_ridge", RbfKernelRidge,
                                   list(itertools.product(CONFIG["kernel"]["alpha_grid"], CONFIG["kernel"]["gamma_grid"])))}
WAPDA_SERIES = {t.key: t for t in TARGETS if t.node_id != "warsak"}  # Warsak is not in FFC


def ffc_targets(nodes: list[str]) -> list[Target]:
    """Inflow at every FFC node, plus the R5C outflow series (Tarbela, Mangla, Jinnah, Chashma)."""
    targets = [WAPDA_SERIES.get(f"{node}_inflow", Target(f"{node}_inflow", node, "inflow_cfs", "ffc_inflow")) for node in nodes]
    return targets + [t for t in WAPDA_SERIES.values() if t.variable == "outflow_cfs"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def skill_table(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Persistence-NSE of each model per series, lead and season, plus all seasons pooled."""
    rows = []
    for name, frame in frames.items():
        frame = frame.assign(fold_year=frame["fold_year"].astype(str))
        pooled = frame.assign(fold_year="pooled")
        for (series, lead, season), block in pd.concat([frame, pooled]).groupby(["series", "lead", "fold_year"]):
            rows.append({"model": name, "series": series, "lead": lead, "season": season, "n": len(block),
                         "pnse": metrics.pnse_of_table(block)})
    return pd.DataFrame(rows)


def cell_verdicts(differences: pd.DataFrame) -> pd.DataFrame:
    """Per series and lead: pooled difference and interval, seasons ahead, and whether the bar is met."""
    bar = CONFIG["bar"]
    minimum = {int(lead): value for lead, value in bar["min_difference_by_lead"].items()}
    rows = []
    for (series, lead), cell in differences.groupby(["series", "lead"]):
        pooled = cell[cell["fold_year"] == "pooled"].iloc[0]
        by_season = cell[cell["fold_year"] != "pooled"]
        ahead = int((by_season["difference"] > 0).sum())
        rows.append({"series": series, "lead": lead, "pooled_difference": pooled["difference"], "ci_low": pooled["ci_low"],
                     "ci_high": pooled["ci_high"], "seasons_ahead": ahead, "seasons": len(by_season),
                     "passes": pooled["difference"] >= minimum[lead] and pooled["ci_low"] > 0 and ahead >= bar["min_positive_seasons"],
                     "clearly_worse": pooled["ci_high"] < 0})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ffc_file = REPO_ROOT / CONFIG["dataset"]["ffc_file"]
    print(f"FFC file {ffc_file.name}, sha256 {sha256(ffc_file)}")
    panel = load_ffc_panel(ffc_file)
    views = build_views(panel)
    nodes = sorted(panel["inflow_cfs"].columns)
    tables = {t.key: add_long_leads(build_table(views, t, DEFAULT_GROUPS, measured_nodes=nodes),
                                    views[t.variable].observed, t.node_id, (7,))
              for t in ffc_targets(nodes)}
    tables = {key: table[table.index.year.isin(SEASONS)] for key, table in tables.items()}
    print(f"{len(tables)} series, {sum(len(t) for t in tables.values())} issue days")

    frames = {name: cached(RUN_DIR / f"forecasts_{name}.csv.gz", lambda s=spec: season_frame(s, tables, SEASONS, LEADS))
              for name, spec in SPECS.items()}
    skill_table(frames).to_csv(REPORT_DIR / "skill_by_season.csv", index=False)

    with_pooled = {name: pd.concat([frame.assign(fold_year=frame["fold_year"].astype(str)), frame.assign(fold_year="pooled")])
                   for name, frame in frames.items()}
    differences = paired_differences(with_pooled, "kernel_ridge", ["all_year"], CONFIG["bootstrap"]["block_days"],
                                     CONFIG["bootstrap"]["resamples"])
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdicts = cell_verdicts(differences)
    verdicts.to_csv(REPORT_DIR / "cell_verdicts.csv", index=False)

    named = [tuple(cell) for cell in CONFIG["bar"]["confirmed_cells"]]
    is_named = [(s, lead) in named for s, lead in zip(verdicts["series"], verdicts["lead"])]
    named_rows = verdicts[is_named]
    confirmed = int(named_rows["passes"].sum()) >= CONFIG["bar"]["min_cells"] and not named_rows["clearly_worse"].any()
    pd.DataFrame([{"named_cells_passing": int(named_rows["passes"].sum()), "named_cells_clearly_worse": int(named_rows["clearly_worse"].sum()),
                   "confirmed": confirmed, "all_cells": len(verdicts), "all_cells_passing": int(verdicts["passes"].sum()),
                   "all_cells_clearly_worse": int(verdicts["clearly_worse"].sum())}]).to_csv(REPORT_DIR / "verdict.csv", index=False)
    print(named_rows.round(3).to_string())
    print(f"confirmed: {confirmed}; all cells passing {int(verdicts['passes'].sum())} of {len(verdicts)}, "
          f"clearly worse {int(verdicts['clearly_worse'].sum())}")
    print(f"R5F finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
