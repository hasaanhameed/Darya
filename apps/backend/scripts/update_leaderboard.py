"""Rebuild experiments/reports/LEADERBOARD.md from every experiment's saved forecasts (plan 2.6).

Reads experiments/runs/*/forecasts*.csv.gz (git-ignored run outputs). Runs with several seeds are averaged
into one forecast per model (a seed ensemble) before scoring. Scores are the monsoon median over the series
of each node group: persistence-NSE at leads 1-3, event CSI at FFC Medium and above (lead 2), and the mean
absolute timing error of the monsoon peak (lead 2, days).

Run from apps/backend:
    python -m scripts.update_leaderboard
"""

from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics
from app.forecast.reference_tables import read_ffc_thresholds
from app.forecast.reporting import PRIMARY_YEARS, markdown_table
from app.forecast.targets import TARGETS

BACKEND_DIR = Path(__file__).resolve().parents[1]
RUNS_DIR = BACKEND_DIR / "experiments" / "runs"
OUT_FILE = BACKEND_DIR / "experiments" / "reports" / "LEADERBOARD.md"
KEYS = ["model", "series", "lead", "fold_year", "date"]
GROUP = {target.key: target.group for target in TARGETS}
NODE = {target.key: target.node_id for target in TARGETS}


def load_frames() -> pd.DataFrame:
    parts = []
    for file in sorted(RUNS_DIR.glob("*/forecasts*.csv.gz")):
        frame = pd.read_csv(file, parse_dates=["date"])
        frame["experiment"] = file.parent.name
        parts.append(frame[["experiment", *KEYS, "obs", "pred", "base"]])
    frame = pd.concat(parts, ignore_index=True)
    return (frame.groupby(["experiment", *KEYS], as_index=False)
            .agg(obs=("obs", "first"), pred=("pred", "mean"), base=("base", "first")))


def board(frame: pd.DataFrame) -> pd.DataFrame:
    thresholds = read_ffc_thresholds().set_index("node_id")["medium_cfs"]
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9]) & frame["fold_year"].isin(PRIMARY_YEARS)]
    rows = []
    for (experiment, model, year), block in monsoon.groupby(["experiment", "model", "fold_year"]):
        for group in ("headwater", "boundary_inflow", "main_stem"):
            part = block[block["series"].map(GROUP) == group]
            row = {"experiment": experiment, "model": model, "year": year, "group": group}
            for lead in (1, 2, 3):
                scores = [metrics.persistence_nse(s["obs"].to_numpy(), s["pred"].to_numpy(), s["base"].to_numpy())
                          for _, s in part[part["lead"] == lead].groupby("series") if len(s) > 3]
                row[f"pnse_lead{lead}"] = float(np.median(scores)) if scores else np.nan
            hits = misses = false_alarms = 0
            timing = []
            for series, s in part[part["lead"] == 2].groupby("series"):
                daily = s.set_index("date").sort_index()
                if series.endswith("_outflow"):
                    counts = metrics.categorical_scores(daily["obs"], daily["pred"], thresholds[NODE[series]])
                    hits, misses, false_alarms = hits + counts["hits"], misses + counts["misses"], false_alarms + counts["false_alarms"]
                peaks = metrics.monsoon_peak_errors(s)
                timing += [abs(p["peak_timing_days"]) for p in peaks]
            row["medium_csi_lead2"] = hits / (hits + misses + false_alarms) if hits + misses + false_alarms else np.nan
            row["peak_timing_abs_days"] = float(np.mean(timing)) if timing else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    table = board(load_frames())
    table.to_csv(OUT_FILE.with_suffix(".csv"), index=False)
    text = ["# Leaderboard", "",
            "*Research prototype, not an official flood-warning service.* Monsoon (Jul-Sep) scores, median over the series "
            "of each node group; persistence is 0 by construction. 'medium_csi_lead2' pools the outflow series at FFC "
            "Medium (few events, read with care); 'peak_timing_abs_days' is the mean absolute error of the monsoon "
            "peak day (lead 2). Multi-seed runs are seed ensembles. Rebuild with `python -m scripts.update_leaderboard`.", ""]
    for group in ("main_stem", "headwater", "boundary_inflow"):
        for year in PRIMARY_YEARS:
            part = table[(table["group"] == group) & (table["year"] == year)].drop(columns=["group", "year"])
            part = part.sort_values("pnse_lead2", ascending=False)
            text += [f"## {group.replace('_', ' ')}, {year}", "", markdown_table(part), ""]
    OUT_FILE.write_text("\n".join(text), encoding="utf-8")
    print(f"Wrote {OUT_FILE} with {len(table)} rows")


if __name__ == "__main__":
    main()
