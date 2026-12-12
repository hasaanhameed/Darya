"""Run N10: a fair foundation-model row. From apps/backend: python -m scripts.run_experiment_n10

E10 compared zero-shot Chronos, which sees only a series' own past, with a ridge that also sees the upstream gauges.
Here the ridge is limited to the series' own lags (and, in a second row, the day of the year), so both see the same information.
Chronos, persistence and the full ridge are read from the E10 forecasts, and everything is scored on identical rows.
"""

import hashlib
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics
from app.forecast import neural_experiment as ne
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame, summarise_by_group
from app.forecast.glofas_benchmark import on_identical_rows
from app.forecast.panel import build_views, load_panel
from app.forecast.tabular import build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "N10.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "N10"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "N10"
YEARS = [2022, 2023, 2024, 2025, 2026]
FEATURE_SETS = {"ridge_own_lags": {"own"}, "ridge_own_lags_season": {"own", "season"}}


def own_information_frame(views) -> pd.DataFrame:
    """Forecasts of the own-lags ridges, saved to a checkpoint so the run can resume."""
    path = RUN_DIR / "own_lag_forecasts.csv.gz"
    if path.exists():
        print("own-lag ridges: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    parts = []
    for name, groups in FEATURE_SETS.items():
        tables = {t.key: build_table(views, t, groups) for t in TARGETS}
        spec = ModelSpec(name, lambda a: Ridge(a), CONFIG["ridge"]["alpha_grid"])
        parts.append(forecast_frame(spec, tables, YEARS))
    frame = pd.concat(parts, ignore_index=True)
    frame.to_csv(path, index=False)
    return frame


def paired_differences(frame: pd.DataFrame, model: str, reference: str, resamples: int) -> pd.DataFrame:
    """Persistence-NSE of `model` minus `reference`, per series, lead and primary year, monsoon, with a 95% block-bootstrap interval."""
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9]) & frame["fold_year"].isin([2022, 2025])]
    rows = []
    for (series, lead, year), block in monsoon.groupby(["series", "lead", "fold_year"]):
        by_model = {m: part.set_index("date").sort_index() for m, part in block.groupby("model")}
        if model not in by_model or reference not in by_model:
            continue
        estimate, low, high = metrics.block_bootstrap_delta(by_model[model], by_model[reference], metrics.pnse_of_table, resamples=resamples)
        rows.append({"model": model, "reference": reference, "series": series, "group": ne.GROUP_OF[series], "lead": lead,
                     "fold_year": year, "pnse_difference": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    headline = CONFIG["e10"]["headline_chronos"]
    stored = pd.read_csv(BACKEND_DIR / CONFIG["e10"]["forecasts"], parse_dates=["date"], low_memory=False)
    stored = stored[stored["model"].isin(["persistence", "ridge", headline])]
    own = own_information_frame(build_views(load_panel(dataset)))
    columns = ["date", "series", "lead", "fold_year", "model", "obs", "pred", "base"]
    frame = on_identical_rows(pd.concat([stored[columns], own[columns]], ignore_index=True))
    frame["model"] = frame["model"].replace({"ridge": "ridge_all_inputs", headline: "chronos_zero_shot"})
    print("identical rows per fold year:", frame[frame["model"] == "persistence"].groupby("fold_year").size().to_dict(), flush=True)

    scores = score_frame(frame, ne.GROUP_OF)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    summary = summarise_by_group(scores)
    summary.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)
    comparisons = [("ridge_own_lags", "chronos_zero_shot"), ("ridge_own_lags_season", "chronos_zero_shot"),
                   ("ridge_own_lags", "persistence"), ("ridge_own_lags_season", "persistence"), ("ridge_all_inputs", "ridge_own_lags")]
    paired = pd.concat([paired_differences(frame, m, r, CONFIG["bootstrap"]["resamples"]) for m, r in comparisons], ignore_index=True)
    paired.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    monsoon = summary[summary["period"] == "monsoon"]
    table = monsoon[monsoon["fold_year"].isin([2022, 2025])].pivot_table(index=["group", "fold_year", "lead"], columns="model", values="pnse").round(2)
    table.to_csv(REPORT_DIR / "pnse_by_group_primary_years.csv")
    print(table.to_string())
    paired["clearly_positive"], paired["clearly_negative"] = paired["ci_low"] > 0, paired["ci_high"] < 0
    print(paired.groupby(["model", "reference", "group"])[["clearly_positive", "clearly_negative"]].sum().to_string())
    for (model, year), part in monsoon.groupby(["model", "fold_year"]):
        log_run("N10", f"{model}_{year}", {"model": model, "fold_year": year},
                {f"pnse_{r.group}_lead{r.lead}": r.pnse for r in part.itertuples()}, sha256)
    print(f"N10 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
