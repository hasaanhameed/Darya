"""Run E10: zero-shot Chronos-Bolt and a learning curve of the E1 ridge (plan E10).

Reads only the frozen dataset and the E1 forecasts. Writes forecasts to experiments/runs/E10/ (git-ignored)
and scores, tables and figures to experiments/reports/E10/. Chronos weights are downloaded from the
Hugging Face Hub on first use.

Run from apps/backend:
    python -m scripts.run_experiment_e10
"""

import hashlib
import json
import time
import tomllib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch

from app.forecast import foundation_models, reporting
from app.forecast.evaluation import category_table, score_frame, summarise_by_group, usable_rows
from app.forecast.folds import ALL_FOLD_YEARS, PRIMARY_TEST_YEARS
from app.forecast.glofas_benchmark import on_identical_rows
from app.forecast.learning_curve import learning_curve_frame
from app.forecast.panel import build_views, load_panel
from app.forecast.tabular import DEFAULT_GROUPS, LEADS, build_table
from app.forecast.targets import TARGETS

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E10.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E10"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E10"
SEED = 0
HEADLINE_CHRONOS = "chronos_small_ctx128"   # chosen before seeing any score: the largest model and the longest context
ALL_YEARS_COUNT = max(CONFIG["learning_curve"]["year_counts"])


def chronos_frame(views, tables, model_name: str, context_days: int, predictor) -> pd.DataFrame:
    """Forecast frame (E1 columns) of one Chronos-Bolt model and context length, for every fold year."""
    label = f"chronos_{model_name.split('-')[-1]}_ctx{context_days}"
    parts = []
    for target in TARGETS:
        table = tables[target.key]
        contexts = foundation_models.usable_contexts(
            foundation_models.context_matrix(views[target.variable], target.node_id, context_days))
        contexts = contexts.loc[contexts.index.intersection(table.index)]
        medians = foundation_models.forecast_rows(contexts, predictor)
        for test_year in ALL_FOLD_YEARS:
            test_days = contexts.index[contexts.index.year == test_year]
            for lead in LEADS:
                rows = usable_rows(table, lead, test_days)
                if len(rows) < 10:
                    continue
                parts.append(pd.DataFrame({
                    "date": rows.index + pd.Timedelta(days=lead - 1), "series": target.key, "lead": lead,
                    "fold_year": test_year, "model": label, "parameter": "None",
                    "obs": rows[f"obs_h{lead}_cfs"].to_numpy(), "pred": medians.loc[rows.index, f"lead{lead}"].to_numpy(),
                    "base": rows["base_cfs"].to_numpy()}))
    return pd.concat(parts, ignore_index=True)


def run_chronos(views, tables) -> tuple[list[pd.DataFrame], dict]:
    """Chronos frames, or an empty list and the reason when Chronos cannot run."""
    notes = {}
    frames = []
    try:
        import chronos
        notes["chronos_forecasting_version"] = getattr(chronos, "__version__", "unknown")
    except ImportError as error:
        return [], {"unavailable_reason": f"chronos-forecasting is not installed: {error}"}
    for model_name in CONFIG["chronos"]["models"]:
        try:
            predictor = foundation_models.chronos_median_predictor(model_name, CONFIG["chronos"]["threads"])
        except Exception as error:   # download or load failure: record it and go on
            notes[f"{model_name}_error"] = repr(error)[:300]
            continue
        for context_days in CONFIG["chronos"]["context_days"]:
            began = time.perf_counter()
            frames.append(chronos_frame(views, tables, model_name, context_days, predictor))
            notes[f"{model_name}_ctx{context_days}_seconds"] = round(time.perf_counter() - began)
            print(f"{model_name} context {context_days} done in {notes[f'{model_name}_ctx{context_days}_seconds']}s")
    return frames, notes


def plot_learning_curve(summary: pd.DataFrame, path: Path) -> None:
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    for axis, group in zip(axes, reporting.GROUP_ORDER):
        for year in PRIMARY_TEST_YEARS:
            part = summary[(summary["group"] == group) & (summary["fold_year"] == year) & (summary["lead"] == 2)]
            axis.plot(part["years_label"], part["pnse"], reporting.LINE_STYLES[year], marker="o", label=str(year))
        axis.axhline(0, color="black", linewidth=1)
        axis.set_title(group.replace("_", " "))
        axis.set_xlabel("Training years (nearest first)")
    axes[0].set_ylabel("Persistence-NSE, lead 2 (mean over series)")
    axes[0].set_ylim(-1.5, 1)
    axes[-1].legend(title="Test year", fontsize=7)
    reporting.save(figure, path)


def plot_chronos_vs_ridge(summary: pd.DataFrame, models: list[str], path: Path) -> None:
    data = summary[(summary["period"] == "monsoon") & (summary["lead"] == 2) & summary["model"].isin(models)]
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    width = 0.8 / len(models)
    for axis, year in zip(axes, PRIMARY_TEST_YEARS):
        for position, model in enumerate(models):
            part = data[(data["model"] == model) & (data["fold_year"] == year)].set_index("group").reindex(reporting.GROUP_ORDER)
            axis.bar(np.arange(3) + position * width, part["pnse"].clip(-3, 1), width, label=model)
        axis.axhline(0, color="black", linewidth=1)
        axis.set_xticks(np.arange(3) + 0.4 - width / 2, [g.replace("_", " ") for g in reporting.GROUP_ORDER])
        axis.set_title(f"{year}, lead 2")
    axes[0].set_ylabel("Persistence-NSE (mean over series, clipped at -3)")
    axes[0].legend(fontsize=6)
    reporting.save(figure, path)


def main() -> None:
    started = time.perf_counter()
    torch.set_num_threads(CONFIG["chronos"]["threads"])
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dataset_file = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset_file.read_bytes()).hexdigest()
    views = build_views(load_panel(dataset_file))
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    group_of = {t.key: t.group for t in TARGETS}
    node_of = {t.key: t.node_id for t in TARGETS}
    tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}

    chronos_frames, notes = run_chronos(views, tables)
    began = time.perf_counter()
    curve = learning_curve_frame(tables, ALL_FOLD_YEARS, CONFIG["learning_curve"]["year_counts"],
                                 CONFIG["learning_curve"]["alpha_grid"])
    notes["learning_curve_seconds"] = round(time.perf_counter() - began)
    curve["model"] = curve["model"].replace({f"ridge_last{ALL_YEARS_COUNT}": "ridge_last_all"})
    curve.to_csv(RUN_DIR / "learning_curve_forecasts.csv.gz", index=False)

    e1 = pd.read_csv(BACKEND_DIR / CONFIG["e1"]["forecasts"], parse_dates=["date"], low_memory=False)
    e1 = e1[e1["model"].isin(["persistence", "ridge"])]
    curve_columns = [c for c in curve.columns if c in e1.columns]
    all_frames = [e1, *chronos_frames, curve[curve_columns]]
    frame = on_identical_rows(pd.concat(all_frames, ignore_index=True))
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    print("identical rows per fold year:", frame[frame["model"] == "persistence"].groupby("fold_year").size().to_dict())

    scores = score_frame(frame, group_of)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    summary = summarise_by_group(scores)
    summary.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    categories = pd.concat([category_table(frame[frame["fold_year"].isin(PRIMARY_TEST_YEARS)], node_of, name)
                            for name in ("low", "medium")], ignore_index=True)
    categories.to_csv(REPORT_DIR / "categorical_scores.csv", index=False)

    curve_rows = summary[summary["model"].str.startswith("ridge_last") & (summary["period"] == "monsoon")].copy()
    curve_rows["years"] = curve_rows["model"].str.replace("ridge_last", "").replace({"_all": "all"})
    curve_rows["years_label"] = pd.Categorical(curve_rows["years"], ["1", "2", "3", "all"], ordered=True)
    curve_rows = curve_rows.sort_values(["group", "fold_year", "lead", "years_label"])
    curve_rows.to_csv(REPORT_DIR / "learning_curve_by_group.csv", index=False)
    training_size = (curve.groupby(["series", "fold_year", "model", "lead"])
                     .agg(train_rows=("train_rows", "first"), train_years=("train_years", "first")).reset_index())
    training_size.to_csv(REPORT_DIR / "learning_curve_training_size.csv", index=False)
    plot_learning_curve(curve_rows, REPORT_DIR / "learning_curve.png")

    chronos_models = sorted(m for m in frame["model"].unique() if m.startswith("chronos"))
    if chronos_models:
        plot_chronos_vs_ridge(summary, ["ridge", HEADLINE_CHRONOS, "chronos_tiny_ctx64"], REPORT_DIR / "chronos_vs_ridge_by_group.png")
        reporting.skill_vs_lead(scores, REPORT_DIR / "skill_vs_lead.png", ["ridge", *chronos_models])
        reporting.hydrographs(frame, REPORT_DIR / "hydrographs.png",
                              ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                              ["ridge", HEADLINE_CHRONOS])
        reporting.performance_diagram(categories[categories["category"] == "low"],
                                      REPORT_DIR / "performance_diagram_low.png", "FFC Low")
        intervals = reporting.pnse_confidence_intervals(frame, ["ridge", *chronos_models], CONFIG["bootstrap"]["resamples"])
        intervals.to_csv(REPORT_DIR / "pnse_confidence_intervals.csv", index=False)

    notes.update({"dataset_sha256_12": sha256[:12], "seed": SEED, "total_seconds": round(time.perf_counter() - started),
                  "torch_version": torch.__version__})
    (REPORT_DIR / "run_notes.json").write_text(json.dumps(notes, indent=2))
    print(json.dumps(notes, indent=2))


if __name__ == "__main__":
    main()
