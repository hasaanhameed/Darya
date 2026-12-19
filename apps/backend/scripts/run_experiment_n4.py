"""Run N4: can the dam release be predicted better than "hold the last release"? From apps/backend: python -m scripts.run_experiment_n4

Targets are the three dam outflows (Tarbela, Warsak, Mangla). Each model is scored cross-validated (2022, 2025) and forward in time.
Every (scheme, model) result is written to experiments/runs/N4/ as soon as it is done, so an interrupted run resumes.
"""

import hashlib
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from app.forecast import metrics
from app.forecast import neural_experiment as ne
from app.forecast.baselines import DampedTrend, Persistence, Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame
from app.forecast.extrapolation import PeakWeighted
from app.forecast.forward_evaluation import forward_frame
from app.forecast.panel import build_views, load_panel
from app.forecast.release_hurdle import hurdle_frame
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "N4.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "N4"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "N4"
DAM_SERIES = ["tarbela_outflow", "warsak_outflow", "mangla_outflow"]


def checkpointed(name: str, make) -> pd.DataFrame:
    """Load `name` from its checkpoint, or compute it and save it at once."""
    path = RUN_DIR / f"{name}.csv.gz"
    if path.exists():
        print(f"{name}: loaded from checkpoint", flush=True)
        return pd.read_csv(path, parse_dates=["date"])
    started = time.perf_counter()
    frame = make()
    frame.to_csv(path, index=False)
    print(f"{name}: done in {time.perf_counter() - started:.0f}s", flush=True)
    return frame


def event_scores(frame: pd.DataFrame) -> pd.DataFrame:
    """Will the release move? AUC of the hurdle probability and of the last-day change, and Brier skill against the training base rate."""
    rows = []
    hurdle = frame[frame["model"] == "hurdle_expected"]
    for (series, lead, year), block in hurdle.groupby(["series", "lead", "fold_year"]):
        block = block[block["date"].dt.month.isin([7, 8, 9])]
        event = block["event"].to_numpy(dtype=bool)
        if event.all() or not event.any():
            continue
        brier = np.mean((block["probability"] - event) ** 2)
        brier_rate = np.mean((block["base_rate"] - event) ** 2)
        rows.append({"series": series, "lead": lead, "fold_year": year, "n": len(block), "event_rate": event.mean(),
                     "auc_hurdle": roc_auc_score(event, block["probability"]), "auc_last_day_change": roc_auc_score(event, block["momentum"]),
                     "brier_skill_vs_base_rate": 1 - brier / brier_rate})
    return pd.DataFrame(rows)


def intervals(frame: pd.DataFrame, models: list[str], reference: str, years: list[int]) -> pd.DataFrame:
    """Persistence-NSE of each model against the last known value, and the difference to `reference`, with 95% block-bootstrap intervals (monsoon)."""
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9]) & frame["fold_year"].isin(years)]
    rows = []
    for (series, lead, year), block in monsoon.groupby(["series", "lead", "fold_year"]):
        by_model = {m: part.drop_duplicates("date").set_index("date").sort_index() for m, part in block.groupby("model")}
        if reference not in by_model:
            continue
        for model in models:
            if model not in by_model:
                continue
            own, own_low, own_high = metrics.block_bootstrap_delta(by_model[model], by_model[model].assign(pred=by_model[model]["base"]), metrics.pnse_of_table)
            diff, low, high = metrics.block_bootstrap_delta(by_model[model], by_model[reference], metrics.pnse_of_table)
            rows.append({"series": series, "lead": lead, "fold_year": year, "model": model, "pnse": own, "pnse_low": own_low, "pnse_high": own_high,
                         f"minus_{reference}": diff, "diff_low": low, "diff_high": high})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    views = build_views(load_panel(dataset))
    tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS if t.key in DAM_SERIES}
    alphas, threshold = CONFIG["hurdle"]["alpha_grid"], CONFIG["hurdle"]["threshold"]
    specs = [ModelSpec("persistence", lambda _: Persistence()), ModelSpec("persistence_trend", lambda _: DampedTrend()),
             ModelSpec("ridge", lambda a: Ridge(a), alphas), ModelSpec("ridge_peak_weighted", lambda a: PeakWeighted(a), alphas)]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    schemes = {"cv": (CONFIG["folds"]["test_years"], lambda s, y: forecast_frame(s, tables, y), False),
               "forward": (CONFIG["folds"]["forward_test_years"], lambda s, y: forward_frame(s, tables, y), True)}
    frames = []
    for scheme, (years, run_spec, forward) in schemes.items():
        for spec in specs:
            part = checkpointed(f"{scheme}_{spec.name}", lambda: run_spec(spec, years))
            frames.append(part.drop(columns=[c for c in ("parameter", "train_rows") if c in part]).assign(scheme=scheme))
        part = checkpointed(f"{scheme}_hurdle_t{threshold}", lambda: hurdle_frame(tables, years, alphas, forward, threshold))
        frames.append(part.assign(scheme=scheme))
    for other in CONFIG["hurdle"]["sensitivity_thresholds"]:
        part = checkpointed(f"cv_hurdle_t{other}", lambda: hurdle_frame(tables, CONFIG["folds"]["test_years"], alphas, False, other))
        frames.append(part.assign(scheme=f"cv_threshold_{other}"))
    frame = pd.concat(frames, ignore_index=True)

    scores = pd.concat([score_frame(part.drop(columns=["scheme"]), ne.GROUP_OF).assign(scheme=scheme)
                        for scheme, part in frame.groupby("scheme")], ignore_index=True)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    monsoon = scores[scores["period"] == "monsoon"]
    summary = monsoon.pivot_table(index=["scheme", "series", "lead", "fold_year"], columns="model", values="pnse").round(3)
    summary.to_csv(REPORT_DIR / "pnse_by_series.csv")

    models = ["hurdle_expected", "hurdle_hard", "ridge", "ridge_peak_weighted", "persistence_trend"]
    for scheme, years in (("cv", [2022, 2025]), ("forward", [2024, 2025, 2026])):
        part = frame[frame["scheme"] == scheme]
        intervals(part, models, "persistence", years).to_csv(REPORT_DIR / f"intervals_vs_hold_{scheme}.csv", index=False)
    event = pd.concat([event_scores(part).assign(scheme=scheme) for scheme, part in frame.groupby("scheme")], ignore_index=True)
    event.round(3).to_csv(REPORT_DIR / "change_event_scores.csv", index=False)
    print(summary.loc["cv"].round(2).to_string())
    print(summary.loc["forward"].round(2).to_string())
    print(event.round(2).to_string())
    for (scheme, model, year), part in monsoon.groupby(["scheme", "model", "fold_year"]):
        log_run("N4", f"{model}_{scheme}_{year}", {"model": model, "scheme": scheme, "fold_year": year},
                {f"pnse_{r.series}_lead{r.lead}": r.pnse for r in part.itertuples()}, sha256)
    print(f"N4 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
