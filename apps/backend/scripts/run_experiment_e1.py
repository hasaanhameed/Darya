"""Run E1: simple baselines and the evaluation harness (plan E1).

Reads only the frozen dataset named in experiments/configs/E1.toml. Writes forecasts to
experiments/runs/E1/ (git-ignored) and scores, tables and figures to experiments/reports/E1/.

Run from apps/backend:
    python -m scripts.run_experiment_e1
"""

import hashlib
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast import metrics, reporting
from app.forecast.baselines import (Climatology, DampedTrend, GradientBoosting, MuskingumReach, Persistence,
                                    Ridge)
from app.forecast.evaluation import (ModelSpec, category_table, forecast_frame, score_frame, summarise_by_group)
from app.forecast.folds import ALL_FOLD_YEARS, PRIMARY_TEST_YEARS
from app.forecast.panel import build_views, load_panel
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGET_BY_KEY, TARGETS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E1.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E1"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E1"


def model_specs() -> list[ModelSpec]:
    lightgbm_grid = [(leaves, trees) for leaves in CONFIG["lightgbm"]["leaves_grid"]
                     for trees in CONFIG["lightgbm"]["trees_grid"]]
    return [
        ModelSpec("persistence", lambda _: Persistence()),
        ModelSpec("persistence_trend", lambda _: DampedTrend()),
        ModelSpec("climatology", lambda _: Climatology()),
        ModelSpec("ridge", lambda alpha: Ridge(alpha), CONFIG["ridge"]["alpha_grid"]),
        ModelSpec("lightgbm", lambda p: GradientBoosting(*p), lightgbm_grid),
    ]


def main() -> None:
    started = time.perf_counter()
    dataset_file = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset_file.read_bytes()).hexdigest()
    views = build_views(load_panel(dataset_file))
    groups = set(CONFIG["features"]["groups"])
    tables = {target.key: build_table(views, target, groups) for target in TARGETS}
    group_of = {target.key: target.group for target in TARGETS}
    node_of = {target.key: target.node_id for target in TARGETS}
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    frames = []
    for spec in model_specs():
        frames.append(forecast_frame(spec, tables, ALL_FOLD_YEARS))
        print(f"{spec.name} done at {time.perf_counter() - started:.0f}s")
    for series, upstream in CONFIG["muskingum"]["upstream"].items():
        spec = ModelSpec("muskingum", lambda _, nodes=upstream: MuskingumReach(nodes))
        frames.append(forecast_frame(spec, {series: tables[series]}, ALL_FOLD_YEARS))
    frame = pd.concat(frames, ignore_index=True)
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)

    scores = score_frame(frame, group_of)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    summary = summarise_by_group(scores)
    summary.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    categories = pd.concat([category_table(frame[frame["fold_year"].isin(PRIMARY_TEST_YEARS)], node_of, name)
                            for name in ("low", "medium", "high")], ignore_index=True)
    categories.to_csv(REPORT_DIR / "categorical_scores.csv", index=False)

    peaks = []
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9])]
    for (model, series, lead, year), block in monsoon.groupby(["model", "series", "lead", "fold_year"]):
        peaks += [{"model": model, "series": series, "lead": lead, "fold_year": year, **row}
                  for row in metrics.monsoon_peak_errors(block)]
    pd.DataFrame(peaks).to_csv(REPORT_DIR / "monsoon_peaks.csv", index=False)

    # Diebold-Mariano tests against persistence, per series and lead, Holm-adjusted across series
    tests = []
    primary = monsoon[monsoon["fold_year"].isin(PRIMARY_TEST_YEARS)]
    for model in ("persistence_trend", "ridge", "lightgbm", "muskingum"):
        for (year, lead), block in primary[primary["model"] == model].groupby(["fold_year", "lead"]):
            rows = []
            for series, part in block.groupby("series"):
                part = part.sort_values("date")
                statistic, p_value = metrics.diebold_mariano(
                    (part["obs"] - part["pred"]).to_numpy() ** 2, (part["obs"] - part["base"]).to_numpy() ** 2, lead)
                rows.append({"model": model, "series": series, "lead": lead, "fold_year": year,
                             "dm_statistic": statistic, "p_value": p_value})
            adjusted = metrics.holm_correction([row["p_value"] for row in rows])
            tests += [{**row, "p_holm": holm} for row, holm in zip(rows, adjusted)]
    pd.DataFrame(tests).to_csv(REPORT_DIR / "diebold_mariano_vs_persistence.csv", index=False)

    intervals = reporting.pnse_confidence_intervals(frame, ["persistence_trend", "ridge", "lightgbm", "muskingum"],
                                                    CONFIG["bootstrap"]["resamples"])
    intervals.to_csv(REPORT_DIR / "pnse_confidence_intervals.csv", index=False)

    models_plotted = ["persistence_trend", "ridge", "lightgbm"]
    reporting.skill_vs_lead(scores, REPORT_DIR / "skill_vs_lead.png", models_plotted)
    reporting.delta_heatmap(scores, "ridge", REPORT_DIR / "heatmap_ridge.png")
    reporting.hydrographs(frame, REPORT_DIR / "hydrographs.png",
                          ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                          ["ridge", "lightgbm"])
    low = categories[categories["category"] == "low"]
    reporting.performance_diagram(low, REPORT_DIR / "performance_diagram_low.png", "FFC Low")
    reporting.performance_diagram(categories[categories["category"] == "medium"],
                                  REPORT_DIR / "performance_diagram_medium.png", "FFC Medium")
    bar = intervals[(intervals["model"] == "ridge") & (intervals["lead"] == 2)].copy()
    bar["label"] = bar["series"] + " " + bar["fold_year"].astype(str)
    bar = bar.rename(columns={"pnse": "estimate", "ci_low": "low", "ci_high": "high"})
    reporting.interval_bars(bar.sort_values("label"), REPORT_DIR / "ridge_vs_persistence_lead2.png",
                            "Persistence-NSE of ridge at lead 2 (95% block-bootstrap interval)")

    for (model, year, period), part in summary.groupby(["model", "fold_year", "period"]):
        log_run("E1", f"{model}_{year}_{period}", {"model": model, "fold_year": year, "period": period},
                {f"pnse_{row.group}_lead{row.lead}": row.pnse for row in part.itertuples()}, sha256)
    print(f"E1 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
