"""Run N3: strict forward-in-time evaluation. From apps/backend: python -m scripts.run_experiment_n3

Compares each model fitted with cross-validation (trains on other years, including later ones) with the same
model fitted only on earlier years. The gap is how much the cross-validated scores flatter real-time skill.
"""

import hashlib
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast import neural_experiment as ne
from app.forecast.baselines import Persistence, Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame, summarise_by_group
from app.forecast.extrapolation import PeakWeighted
from app.forecast.forward_evaluation import forward_frame
from app.forecast.panel import build_views, load_panel
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "N3.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "N3"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "N3"


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    views = build_views(load_panel(dataset))
    tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}
    years = CONFIG["folds"]["forward_test_years"]
    alphas = CONFIG["ridge"]["alpha_grid"]
    specs = [ModelSpec("persistence", lambda _: Persistence()),
             ModelSpec("ridge", lambda a: Ridge(a), alphas),
             ModelSpec("ridge_peak_weighted", lambda a: PeakWeighted(a), alphas)]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    frames = []
    for spec in specs:
        frames.append(forecast_frame(spec, tables, years).assign(scheme="cross_validated", train_rows=pd.NA))
        frames.append(forward_frame(spec, tables, years).assign(scheme="forward"))
        print(f"{spec.name} done at {time.perf_counter() - started:.0f}s", flush=True)
    frame = pd.concat(frames, ignore_index=True)
    frame.drop(columns=["parameter"]).to_csv(RUN_DIR / "forecasts.csv.gz", index=False)

    scores = []
    for scheme, part in frame.groupby("scheme"):
        scores.append(score_frame(part.drop(columns=["scheme"]), ne.GROUP_OF).assign(scheme=scheme))
    scores = pd.concat(scores, ignore_index=True)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    summary = pd.concat([summarise_by_group(scores[scores["scheme"] == s].drop(columns=["scheme"])).assign(scheme=s)
                         for s in scores["scheme"].unique()], ignore_index=True)
    summary.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    monsoon = summary[summary["period"] == "monsoon"]
    wide = monsoon.pivot_table(index=["model", "group", "lead", "fold_year"], columns="scheme", values="pnse").reset_index()
    wide["optimism"] = wide["cross_validated"] - wide["forward"]
    wide.round(3).to_csv(REPORT_DIR / "optimism_by_group.csv", index=False)

    training = frame[frame["scheme"] == "forward"].groupby(["fold_year", "series", "lead"])["train_rows"].first()
    training.groupby("fold_year").median().to_csv(REPORT_DIR / "median_training_rows.csv")

    ridge = wide[wide["model"].isin(["ridge", "ridge_peak_weighted"])]
    print(ridge.pivot_table(index=["model", "group", "fold_year"], columns="lead", values=["cross_validated", "forward"]).round(2).to_string())
    print(ridge.groupby(["model", "group"])["optimism"].mean().round(3).to_string())
    for (model, scheme, year), part in monsoon.groupby(["model", "scheme", "fold_year"]):
        log_run("N3", f"{model}_{scheme}_{year}", {"model": model, "scheme": scheme, "fold_year": year},
                {f"pnse_{r.group}_lead{r.lead}": r.pnse for r in part.itertuples()}, sha256)
    print(f"N3 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
