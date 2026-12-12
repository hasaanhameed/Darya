"""Shared steps of the neural experiments E2-E9: prepare the data files, run arms over seeds, summarise.

An *arm* is a named `NetConfig`. Each arm is trained for every held-out year and seed, and the forecast
frames are stacked (columns of metrics.py plus `model` = arm name and `seed`).
"""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics, reporting
from app.forecast.evaluation import score_frame
from app.forecast.neural_models import NetConfig
from app.forecast.neural_training import Job, run_jobs, save_data
from app.forecast.panel import build_views, load_panel
from app.forecast.sequence_data import BASE_CHANNELS, build_sequence_data, usable_issue_days
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS

BACKEND_DIR = Path(__file__).resolve().parents[2]
NEURAL_DIR = BACKEND_DIR / "experiments" / "runs" / "neural"
GROUP_OF = {target.key: target.group for target in TARGETS}
NODE_OF = {target.key: target.node_id for target in TARGETS}
SEEDS = (0, 1, 2, 3, 4)
PRIMARY = (2022, 2025)


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_files(dataset_file: Path, window_days: int, channels: list[str], name: str,
                  with_future_rain: bool = False) -> dict[str, str]:
    """Build and store the input windows (and, once, the E1 feature tables and ridge penalties)."""
    import pickle

    views = build_views(load_panel(dataset_file))
    data = build_sequence_data(views, usable_issue_days(views), window_days, channels, with_future_rain)
    files = {"data": save_data(data, NEURAL_DIR / f"{name}.pkl")}
    tables_file = NEURAL_DIR / "tables.pkl"
    if not tables_file.exists():
        tables = {target.key: build_table(views, target, DEFAULT_GROUPS) for target in TARGETS}
        pickle.dump(tables, open(tables_file, "wb"))
        e1 = pd.read_csv(BACKEND_DIR / "experiments" / "runs" / "E1" / "forecasts.csv.gz", low_memory=False)
        ridge = e1[e1["model"] == "ridge"].drop_duplicates(["series", "lead", "fold_year"])
        penalties = ridge.groupby(["series", "lead"])["parameter"].agg(lambda s: float(s.mode().iloc[0]))
        (NEURAL_DIR / "ridge_alphas.json").write_text(json.dumps({f"{s}|{l}": a for (s, l), a in penalties.items()}))
    files["tables"] = str(tables_file)
    return files


def run_arms(arms: dict[str, NetConfig], data_files: dict[str, str], years=PRIMARY, seeds=SEEDS,
             workers: int = 6, label: str = "", **job_extras) -> pd.DataFrame:
    """Train every arm for every year and seed. `data_files` maps window length key to data path; an arm picks
    its file by `data_file_key` in `NetConfig.extra` (default "data")."""
    jobs = []
    for name, config in arms.items():
        data_key = dict(config.extra).get("data", "data")
        for year in years:
            for seed in seeds:
                jobs.append(Job(name, config, year, seed, data_files[data_key], tables_file=data_files["tables"],
                                **job_extras))
    return pd.concat(run_jobs(jobs, workers, label), ignore_index=True)


def seed_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Per arm, series, lead, year and period: persistence-NSE averaged over seeds, with the spread (monsoon and all)."""
    parts = []
    for seed, block in frame.groupby("seed"):
        scores = score_frame(block, GROUP_OF)
        scores["seed"] = seed
        parts.append(scores)
    scores = pd.concat(parts)
    keys = ["model", "series", "group", "lead", "fold_year", "period"]
    return (scores.groupby(keys).agg(pnse_mean=("pnse", "mean"), pnse_sd=("pnse", "std"), rmse_cfs=("rmse_cfs", "mean"),
                                     n=("n", "first")).reset_index())


def ensemble_frame(frame: pd.DataFrame, suffix: str = "") -> pd.DataFrame:
    """One forecast per arm: the mean over seeds (a seed ensemble)."""
    keys = ["model", "series", "lead", "fold_year", "date"]
    grouped = frame.groupby(keys, as_index=False).agg(obs=("obs", "first"), base=("base", "first"), pred=("pred", "mean"))
    return grouped.assign(model=grouped["model"] + suffix)


def group_table(summary: pd.DataFrame, period: str = "monsoon") -> pd.DataFrame:
    """Median over series of the seed-mean persistence-NSE: rows (arm, group, year), columns leads."""
    part = summary[summary["period"] == period]
    table = part.groupby(["model", "group", "fold_year", "lead"])["pnse_mean"].median().unstack("lead")
    return table.rename(columns=lambda lead: f"lead{lead}").reset_index()


def delta_vs_reference(frame: pd.DataFrame, arm: str, reference: pd.DataFrame, reference_name: str = "ridge",
                       lead: int = 2, resamples: int = 300) -> pd.DataFrame:
    """Change in persistence-NSE of the arm's seed ensemble over a reference forecast, with a block-bootstrap interval."""
    ensemble = ensemble_frame(frame[frame["model"] == arm])
    rows = []
    reference = reference[(reference["model"] == reference_name)]
    monsoon = lambda t: t[t["date"].dt.month.isin([7, 8, 9])]
    for (series, year), block in monsoon(ensemble[ensemble["lead"] == lead]).groupby(["series", "fold_year"]):
        other = monsoon(reference[(reference["series"] == series) & (reference["fold_year"] == year)
                                  & (reference["lead"] == lead)])
        mine = block.set_index("date").sort_index()
        theirs = other.set_index("date").sort_index()
        if len(mine) < 20 or len(theirs) < 20:
            continue
        estimate, low, high = metrics.block_bootstrap_delta(mine, theirs, metrics.pnse_of_table, resamples=resamples)
        rows.append({"arm": arm, "series": series, "fold_year": year, "lead": lead, "delta_pnse": estimate,
                     "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def read_reference_frame(name: str = "E1") -> pd.DataFrame:
    return pd.read_csv(BACKEND_DIR / "experiments" / "runs" / name / "forecasts.csv.gz", parse_dates=["date"],
                       low_memory=False)
