"""Run E11: GloFAS reanalysis scored through the E1 harness (plan E11).

Reads only the frozen dataset and the E1 forecasts. Writes forecasts to experiments/runs/E11/ (git-ignored)
and scores, tables and figures to experiments/reports/E11/.

Run from apps/backend:
    python -m scripts.run_experiment_e11
"""

import hashlib
import time
import tomllib
from pathlib import Path

import pandas as pd

from app.forecast import glofas_benchmark as gb
from app.forecast import metrics, reporting
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, category_table, forecast_frame, score_frame, summarise_by_group
from app.forecast.folds import ALL_FOLD_YEARS, PRIMARY_TEST_YEARS
from app.forecast.panel import build_views, load_panel
from app.forecast.reference_tables import read_ffc_thresholds
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E11.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E11"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E11"
COMPARED = ["persistence", "ridge", *gb.NOT_ASOF_MODELS, gb.MODEL_LEGAL, gb.MODEL_LEGAL_RIDGE]


def main() -> None:
    started = time.perf_counter()
    dataset_file = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset_file.read_bytes()).hexdigest()
    views = build_views(load_panel(dataset_file))
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    group_of = {t.key: t.group for t in TARGETS}
    node_of = {t.key: t.node_id for t in TARGETS}

    tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}
    glofas_tables = {t.key: build_table(views, t, DEFAULT_GROUPS | {"glofas"}) for t in TARGETS}
    glofas = gb.glofas_cfs(views["discharge_m3s"])
    legal_lag5 = views["discharge_m3s"].lagged(gb.LEGAL_GLOFAS_LAG_DAYS)

    benchmark = gb.benchmark_frame(tables, glofas, legal_lag5, ALL_FOLD_YEARS)
    legal_ridge = forecast_frame(ModelSpec(gb.MODEL_LEGAL_RIDGE, lambda alpha: Ridge(alpha), CONFIG["ridge"]["alpha_grid"]),
                                 glofas_tables, ALL_FOLD_YEARS)
    e1 = pd.read_csv(REPO_ROOT / "apps" / "backend" / CONFIG["e1"]["forecasts"], parse_dates=["date"])
    e1 = e1[e1["model"].isin(["persistence", "ridge"])]
    frame = gb.on_identical_rows(pd.concat([e1, benchmark, legal_ridge], ignore_index=True))
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    rows_kept = frame[frame["model"] == "persistence"].groupby("fold_year").size()
    print("identical rows per fold year:", rows_kept.to_dict())

    scores = score_frame(frame, group_of)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    summary = summarise_by_group(scores)
    summary.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    categories = pd.concat([category_table(frame[frame["fold_year"].isin(PRIMARY_TEST_YEARS)], node_of, name)
                            for name in ("low", "medium")], ignore_index=True)
    categories.to_csv(REPORT_DIR / "categorical_scores.csv", index=False)

    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9]) & frame["fold_year"].isin(PRIMARY_TEST_YEARS)]
    tests = []
    for model in COMPARED[1:]:
        for (year, lead), block in monsoon[monsoon["model"] == model].groupby(["fold_year", "lead"]):
            rows = []
            for series, part in block.groupby("series"):
                part = part.sort_values("date")
                statistic, p_value = metrics.diebold_mariano(
                    (part["obs"] - part["pred"]).to_numpy() ** 2, (part["obs"] - part["base"]).to_numpy() ** 2, lead)
                rows.append({"model": model, "series": series, "lead": lead, "fold_year": year,
                             "dm_statistic": statistic, "p_value": p_value})
            tests += [{**row, "p_holm": holm} for row, holm in
                      zip(rows, metrics.holm_correction([row["p_value"] for row in rows]))]
    pd.DataFrame(tests).to_csv(REPORT_DIR / "diebold_mariano_vs_persistence.csv", index=False)

    intervals = reporting.pnse_confidence_intervals(frame, COMPARED[1:], CONFIG["bootstrap"]["resamples"])
    intervals.to_csv(REPORT_DIR / "pnse_confidence_intervals.csv", index=False)

    series_nodes = {t.key: (t.variable, t.node_id) for t in TARGETS}
    measured = {variable: views[variable].observed for variable in ("outflow_cfs", "inflow_cfs")}
    ratios = gb.monsoon_peak_ratios(measured, glofas, PRIMARY_TEST_YEARS, series_nodes)
    ratios.to_csv(REPORT_DIR / "peak_ratio_measured_nodes.csv", index=False)

    thresholds = read_ffc_thresholds().set_index("node_id")
    extra = []
    for node in CONFIG["extra_peak_nodes"]["nodes"]:
        for year in PRIMARY_TEST_YEARS:
            values = glofas[node][(glofas.index.year == year) & glofas.index.month.isin([7, 8, 9])]
            record = thresholds.loc[node, "historic_peak_cfs"]
            extra.append({"node_id": node, "year": year, "glofas_monsoon_peak_cfs": values.max(),
                          "ffc_historic_peak_cfs": record, "ffc_high_cfs": thresholds.loc[node, "high_cfs"],
                          "glofas_share_of_historic_peak": values.max() / record if record == record else float("nan"),
                          "glofas_days_at_or_above_high": int((values >= thresholds.loc[node, "high_cfs"]).sum())})
    pd.DataFrame(extra).to_csv(REPORT_DIR / "peak_glofas_unmeasured_nodes.csv", index=False)

    figure_models = ["ridge", gb.MODEL_BIAS_CORRECTED, gb.MODEL_ANCHORED, gb.MODEL_LEGAL, gb.MODEL_LEGAL_RIDGE]
    reporting.skill_vs_lead(scores, REPORT_DIR / "skill_vs_lead.png", figure_models)
    reporting.hydrographs(frame, REPORT_DIR / "hydrographs.png",
                          ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                          [gb.MODEL_RAW, gb.MODEL_BIAS_CORRECTED, "ridge"])
    reporting.performance_diagram(categories[categories["category"] == "low"],
                                  REPORT_DIR / "performance_diagram_low.png", "FFC Low")
    reporting.performance_diagram(categories[categories["category"] == "medium"],
                                  REPORT_DIR / "performance_diagram_medium.png", "FFC Medium")
    plot_peak_ratios(ratios, REPORT_DIR / "peak_ratio.png")
    print(f"E11 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


def plot_peak_ratios(ratios: pd.DataFrame, path: Path) -> None:
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots(figsize=(7, 3.6))
    pivot = ratios.pivot(index="series", columns="year", values="ratio_monsoon_peak")
    pivot.plot.bar(ax=axis)
    axis.axhline(1, color="black", linewidth=1)
    axis.set(ylabel="GloFAS monsoon peak / measured peak (cfs ratio)", xlabel="", title="Does GloFAS reach the measured peak?")
    axis.tick_params(axis="x", labelsize=7, rotation=30)
    reporting.save(figure, path)


if __name__ == "__main__":
    main()
