"""Run EO-1: what the Sentinel-1 water product can and cannot do (docs/EXPERIMENTS_PLAN.md, EO-1).

Reads only the frozen dataset named in experiments/configs/EO1.toml, never the database.
Writes CSV tables and PNG figures to experiments/reports/EO1/ and a run summary to experiments/runs/EO1/.

Run from apps/backend:
    python -m scripts.run_experiment_eo1
"""

import json
import random
import time
import tomllib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write files only, no window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.forecast import satellite_extent as extent
from app.forecast.dataset_freeze import read_frozen
from app.forecast.panel import load_panel, minimum_lags_by_variable
from app.forecast.reference_tables import read_river_edges

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG_FILE = BACKEND_DIR / "experiments" / "configs" / "EO1.toml"
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "EO1"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "EO1"
NOTICE = "Research prototype, not an official flood warning"
MODEL_COLUMNS = ["loglog_km2", "isotonic_km2", "climatology_km2", "last_pass_km2"]
YEAR_COLOURS = {2022: "tab:red", 2023: "tab:olive", 2024: "tab:green", 2025: "tab:blue", 2026: "tab:purple"}


def save_table(table: pd.DataFrame, name: str) -> None:
    table.to_csv(REPORT_DIR / name, index=False, float_format="%.4g")


def finish_figure(figure, name: str) -> None:
    figure.text(0.01, 0.005, NOTICE, fontsize=7, color="dimgray")
    figure.savefig(REPORT_DIR / name, dpi=130, bbox_inches="tight")
    plt.close(figure)


def plot_passes_and_gaps(passes_by_year: pd.DataFrame, gaps: pd.DataFrame) -> None:
    figure, (left, right) = plt.subplots(1, 2, figsize=(13, 6), gridspec_kw={"width_ratios": [1, 1.3]})
    image = left.imshow(passes_by_year.to_numpy(), aspect="auto", cmap="Blues")
    left.set_xticks(range(len(passes_by_year.columns)), passes_by_year.columns)
    left.set_yticks(range(len(passes_by_year)), passes_by_year.index, fontsize=8)
    for row in range(passes_by_year.shape[0]):
        for column in range(passes_by_year.shape[1]):
            left.text(column, row, passes_by_year.iat[row, column], ha="center", va="center", fontsize=7)
    left.set_title("Days with a pass, Jun-Oct, per reach and year")
    figure.colorbar(image, ax=left, label="days with a pass")
    years = sorted(gaps["year"].unique())
    right.boxplot([gaps[gaps["year"] == year]["gap_days"] for year in years], tick_labels=years)
    right.set_ylabel("days between consecutive passes of a reach")
    right.set_title("Revisit gaps (all reaches pooled)")
    finish_figure(figure, "fig1_passes_and_revisit_gaps.png")


def plot_quality(quality: pd.DataFrame, passes: pd.DataFrame) -> None:
    figure, (left, right) = plt.subplots(1, 2, figsize=(13, 5.5), gridspec_kw={"width_ratios": [1, 1.4]})
    left.hist(passes["covered_fraction"], bins=40, color="tab:blue")
    left.set_xlabel("covered_fraction of the reach strip (0 to 1)")
    left.set_ylabel("number of passes")
    left.set_title("How much of the strip each pass sees")
    ordered = quality.sort_values("share_partial_coverage_flag")
    positions = np.arange(len(ordered))
    right.barh(positions - 0.2, ordered["share_partial_coverage_flag"], height=0.4, label="partial coverage (<90%)")
    right.barh(positions + 0.2, ordered["share_threshold_fallback"], height=0.4, label="threshold fallback (-16 dB)")
    right.set_yticks(positions, ordered["reach_id"], fontsize=8)
    right.set_xlabel("share of passes")
    right.set_title("Quality flags per reach")
    right.legend()
    finish_figure(figure, "fig2_coverage_and_flags.png")


def plot_flood_seasons(full_passes: pd.DataFrame, reaches: list[str], flood_years: list[int], name: str, title: str) -> None:
    columns = 2
    rows = int(np.ceil(len(reaches) / columns))
    figure, axes = plt.subplots(rows, columns, figsize=(13, 3.2 * rows), sharex=True, squeeze=False)
    for axis, reach_id in zip(axes.ravel(), reaches):
        reach = full_passes[full_passes["reach_id"] == reach_id]
        for year, year_passes in reach.groupby("year"):
            highlight = year in flood_years
            axis.plot(year_passes["date"].dt.dayofyear, year_passes["flood_area_km2"], marker="o", ms=3,
                      lw=2 if highlight else 1, alpha=1 if highlight else 0.6, color=YEAR_COLOURS[year], label=str(year))
        axis.set_title(reach_id, fontsize=10)
        axis.set_ylabel("flood_area_km2")
    month_starts = [pd.Timestamp(2023, month, 1).dayofyear for month in range(6, 11)]
    axes.ravel()[0].legend(fontsize=8)
    for axis in axes[-1]:
        axis.set_xticks(month_starts, ["Jun", "Jul", "Aug", "Sep", "Oct"])
    figure.suptitle(title)
    figure.tight_layout()
    finish_figure(figure, name)


def plot_peak_ratios(ratios_by_year: dict[int, pd.DataFrame], region_by_reach: dict[str, str]) -> None:
    figure, axes = plt.subplots(1, len(ratios_by_year), figsize=(13, 6), sharey=True)
    for axis, (year, ratios) in zip(np.atleast_1d(axes), ratios_by_year.items()):
        ordered = ratios.assign(region=ratios["reach_id"].map(region_by_reach)).sort_values(["region", "reach_id"])
        colours = ordered["ratio_to_other_years"].map(lambda ratio: "tab:red" if ratio > 1.25 else "lightgray")
        axis.barh(ordered["reach_id"], ordered["ratio_to_other_years"], color=colours)
        axis.axvline(1, color="black", lw=0.8)
        axis.set_xlabel("peak flood area / median peak of the other years")
        axis.set_title(f"{year} (red: more than 1.25 times normal)")
        axis.tick_params(axis="y", labelsize=8)
    finish_figure(figure, "fig4_peak_ratio_2022_2025.png")


def plot_flow_vs_area(paired: pd.DataFrame, driver_label: str, name: str) -> None:
    reaches = sorted(paired["reach_id"].unique())
    columns = 4
    rows = int(np.ceil(len(reaches) / columns))
    figure, axes = plt.subplots(rows, columns, figsize=(14, 2.9 * rows))
    for axis, reach_id in zip(np.atleast_1d(axes).ravel(), reaches):
        reach = paired[paired["reach_id"] == reach_id]
        axis.scatter(reach["flow_cfs"], reach["flood_area_km2"], c=reach["year"].map(YEAR_COLOURS), s=9)
        curve = extent.fit_isotonic_curve(reach["flow_cfs"].to_numpy(), reach["flood_area_km2"].to_numpy())
        axis.plot(*curve, color="black", lw=1)
        axis.set_title(reach_id, fontsize=9)
        axis.tick_params(labelsize=7)
    for axis in np.atleast_1d(axes).ravel()[len(reaches):]:
        axis.axis("off")
    figure.supxlabel(f"flow_cfs ({driver_label})")
    figure.supylabel("flood_area_km2")
    figure.tight_layout()
    finish_figure(figure, name)


def plot_model_scores(scores: pd.DataFrame, name: str) -> None:
    table = scores.pivot(index="reach_id", columns="model", values="rmse_km2")
    table = table[["isotonic", "loglog", "climatology", "last_pass"]].sort_index()
    figure, axis = plt.subplots(figsize=(13, 5.5))
    table.plot.bar(ax=axis, width=0.85)
    axis.set_ylabel("leave-one-year-out RMSE (flood_area_km2)")
    axis.set_title("Flow-to-flood-area models against two baselines (lower is better)")
    axis.tick_params(axis="x", labelsize=8, rotation=60)
    finish_figure(figure, name)


def fit_flow_models(full_passes, flow_cfs, flow_node_by_reach, config, minimum_lag_days) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Returns (paired data, held-out predictions, per-reach scores) for one flow driver."""
    paired = extent.pair_flow_with_passes(full_passes, flow_cfs, flow_node_by_reach)
    predictions, scores, fold_scores = [], [], []
    for reach_id, reach_pairs in paired.groupby("reach_id"):
        reach_predictions = extent.leave_one_year_out_predictions(
            reach_pairs, full_passes, minimum_lag_days, config["models"]["climatology_half_window_days"])
        if reach_predictions.empty:
            continue
        predictions.append(reach_predictions)
        reach_scores = extent.score_models_for_reach(reach_predictions, MODEL_COLUMNS)
        reach_scores["reach_id"] = reach_id
        reach_scores["flow_rank_correlation"] = extent.flow_flood_rank_correlation(reach_pairs)
        reach_scores["years_used"] = reach_pairs["year"].nunique()
        scores.append(reach_scores)
        complete = reach_predictions.dropna(subset=MODEL_COLUMNS)
        for year, year_rows in complete.groupby("year"):
            for column in MODEL_COLUMNS:
                error = year_rows[column] - year_rows["flood_area_km2"]
                fold_scores.append({"reach_id": reach_id, "held_out_year": year, "model": column.removesuffix("_km2"),
                                    "rmse_km2": float(np.sqrt((error ** 2).mean())), "n_passes": len(year_rows)})
    return paired, pd.concat(predictions), pd.concat(scores), pd.DataFrame(fold_scores)


def main() -> None:
    started = time.time()
    config = tomllib.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    random.seed(config["run"]["seed"])
    np.random.seed(config["run"]["seed"])
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    dataset_file = REPO_ROOT / config["dataset"]["file"]
    min_covered = config["coverage"]["min_covered_fraction"]
    flood_years = config["floods"]["years"]

    long = read_frozen(dataset_file)
    passes = extent.read_reach_passes(long)
    full_passes = extent.full_coverage_passes(passes, min_covered)
    print(f"passes {len(passes)}, full coverage {len(full_passes)}, reaches {passes['reach_id'].nunique()}")

    # 1. Data audit of the product
    passes_by_year = extent.passes_per_reach_year(passes)
    save_table(passes_by_year.reset_index(), "table1_passes_per_reach_year.csv")
    save_table(extent.passes_per_reach_month(passes).reset_index(), "table1b_passes_per_reach_month.csv")
    gaps = extent.revisit_gaps_days(passes)
    save_table(extent.summarise_revisit_gaps(gaps, ["year"]), "table2_revisit_gaps_by_year.csv")
    save_table(extent.summarise_revisit_gaps(gaps, ["reach_id"]), "table2b_revisit_gaps_by_reach.csv")
    full_gaps = extent.revisit_gaps_days(full_passes)
    save_table(extent.summarise_revisit_gaps(full_gaps, ["year"]), "table2c_full_coverage_revisit_gaps_by_year.csv")
    quality = extent.quality_by_reach(passes, min_covered)
    save_table(quality, "table3_quality_by_reach.csv")
    save_table(extent.permanent_water_stability(full_passes), "table4_permanent_water_stability.csv")
    save_table(extent.flood_area_by_month(full_passes).reset_index(), "table5_median_flood_area_by_month.csv")
    implausible = extent.find_implausible_passes(passes, min_covered)
    save_table(implausible, "table6_implausible_passes.csv")
    plot_passes_and_gaps(passes_by_year, gaps)
    plot_quality(quality, passes)

    # 2. Floods of 2022 and 2025 against other years
    region_by_reach = {reach: region for region, reaches in config["regions"].items() for reach in reaches}
    peaks = extent.peak_flood_by_reach_year(full_passes)
    peaks["region"] = peaks["reach_id"].map(region_by_reach)
    save_table(peaks, "table7_peak_flood_by_reach_year.csv")
    peak_table = peaks.pivot(index="reach_id", columns="year", values="peak_flood_area_km2")
    ratios_by_year = {year: extent.peak_ratio_to_other_years(peaks, year) for year in flood_years}
    for year, ratios in ratios_by_year.items():
        ratios["region"] = ratios["reach_id"].map(region_by_reach)
        save_table(ratios, f"table8_peak_ratio_{year}.csv")
    window = extent.revisit_around_window(
        passes, min_covered, tuple(int(part) for part in config["floods"]["peak_window_start"].split("-")),
        tuple(int(part) for part in config["floods"]["peak_window_end"].split("-")))
    save_table(window, "table9_peak_window_coverage.csv")
    for region, reaches in config["regions"].items():
        plot_flood_seasons(full_passes, reaches, flood_years, f"fig3_flood_area_{region}.png",
                           f"Flood area per full-coverage pass, {region} (2022 and 2025 in bold)")
    plot_peak_ratios(ratios_by_year, region_by_reach)

    # 3. Flow against flood area
    panel = load_panel(dataset_file)
    minimum_lag_days = minimum_lags_by_variable()["flood_area_km2"]
    edges = read_river_edges()
    end_node_by_reach = {f"{row.upstream_node_id}_{row.downstream_node_id}": row.downstream_node_id for row in edges.itertuples()}
    drivers = {
        "wapda_outflow_cfs": (panel["outflow_cfs"], config["wapda_driver_node"]),
        "glofas_discharge_cfs": (extent.glofas_m3s_to_cfs(panel["discharge_m3s"]), end_node_by_reach),
    }
    all_scores, all_fold_scores = [], []
    for driver, (flow_cfs, node_by_reach) in drivers.items():
        paired, predictions, scores, fold_scores = fit_flow_models(full_passes, flow_cfs, node_by_reach, config, minimum_lag_days)
        scores["driver"], fold_scores["driver"] = driver, driver
        all_scores.append(scores)
        all_fold_scores.append(fold_scores)
        predictions.to_csv(RUN_DIR / f"loyo_predictions_{driver}.csv", index=False)
        plot_flow_vs_area(paired, driver, f"fig5_flow_vs_flood_area_{driver}.png")
        plot_model_scores(scores, f"fig6_model_rmse_{driver}.png")
    scores = pd.concat(all_scores)
    save_table(scores, "table10_flow_model_scores.csv")
    save_table(pd.concat(all_fold_scores), "table11_flow_model_scores_by_held_out_year.csv")
    summary = scores.pivot_table(index=["driver", "model"], values=["rmse_km2", "mae_km2", "r2"], aggfunc="median")
    print(summary)

    run_summary = {"dataset_sha256_12": dataset_file.stem.removeprefix("observations_"), "seed": config["run"]["seed"],
                   "passes": len(passes), "full_coverage_passes": len(full_passes),
                   "run_seconds": round(time.time() - started, 1)}
    (RUN_DIR / "run_summary.json").write_text(json.dumps(run_summary, indent=2) + "\n", encoding="utf-8")
    print(run_summary)


if __name__ == "__main__":
    main()
