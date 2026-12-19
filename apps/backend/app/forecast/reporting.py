"""The standard figures and tables of plan section 3, reused by every experiment.

Figures are drawn from the forecast frame (metrics.py columns plus `model`, `fold_year`) and the
score tables from evaluation.score_frame. Plots are simple: labelled axes with units, one message each.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.forecast import metrics
from app.forecast.reference_tables import read_ffc_thresholds

GROUP_ORDER = ["headwater", "boundary_inflow", "main_stem"]
PRIMARY_YEARS = [2022, 2025]
LINE_STYLES = {2022: "-", 2025: "--"}
CATEGORY_LINES = [("low_cfs", "FFC Low", ":"), ("medium_cfs", "FFC Medium", "--")]
DISCLAIMER = "Research prototype. Not an official flood warning."


def save(figure, path: Path) -> None:
    figure.text(0.99, 0.005, DISCLAIMER, ha="right", va="bottom", fontsize=6, color="gray")
    figure.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(figure)


def skill_vs_lead(scores: pd.DataFrame, path: Path, models: list[str], period: str = "monsoon") -> None:
    """Median persistence-NSE over the series of each group, by lead; persistence is the zero line."""
    data = scores[(scores["period"] == period) & scores["model"].isin(models)]
    figure, axes = plt.subplots(1, len(GROUP_ORDER), figsize=(4.2 * len(GROUP_ORDER), 3.6), sharey=True)
    for axis, group in zip(axes, GROUP_ORDER):
        for model in models:
            for year in PRIMARY_YEARS:
                part = data[(data["model"] == model) & (data["group"] == group) & (data["fold_year"] == year)]
                median = part.groupby("lead")["pnse"].median()
                axis.plot(median.index, median.values, LINE_STYLES[year], marker="o", label=f"{model} {year}")
        axis.axhline(0, color="black", linewidth=1)
        axis.set_title(group.replace("_", " "))
        axis.set_xlabel("Lead (days)")
        axis.set_xticks([1, 2, 3])
    axes[0].set_ylabel("Persistence-NSE (median over series)")
    axes[0].set_ylim(-1, 1)
    axes[-1].legend(fontsize=6, loc="lower left")
    save(figure, path)


def delta_heatmap(scores: pd.DataFrame, model: str, path: Path, period: str = "monsoon") -> None:
    """Series by lead, coloured by persistence-NSE of `model` (the change versus persistence, which is 0)."""
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    data = scores[(scores["period"] == period) & (scores["model"] == model)]
    for axis, year in zip(axes, PRIMARY_YEARS):
        table = data[data["fold_year"] == year].pivot(index="series", columns="lead", values="pnse")
        image = axis.imshow(table.clip(-1, 1).values, cmap="RdBu", vmin=-1, vmax=1, aspect="auto")
        axis.set_xticks(range(table.shape[1]), table.columns)
        axis.set_yticks(range(table.shape[0]), table.index)
        axis.set_title(f"{model}, {year}")
        axis.set_xlabel("Lead (days)")
        for row in range(table.shape[0]):
            for column in range(table.shape[1]):
                axis.text(column, row, f"{table.values[row, column]:.2f}", ha="center", va="center", fontsize=7)
    figure.colorbar(image, ax=axes, label="Persistence-NSE (clipped to ±1)")
    save(figure, path)


def hydrographs(frame: pd.DataFrame, path: Path, series: list[str], models: list[str], lead: int = 2) -> None:
    """Observed, persistence and model flows for the monsoon of each primary year at the chosen series."""
    thresholds = read_ffc_thresholds().set_index("node_id")
    figure, axes = plt.subplots(len(series), 2, figsize=(11, 2.6 * len(series)), squeeze=False)
    for row, key in enumerate(series):
        for column, year in enumerate(PRIMARY_YEARS):
            axis = axes[row, column]
            part = frame[(frame["series"] == key) & (frame["lead"] == lead) & (frame["fold_year"] == year)]
            part = part[part["date"].dt.month.between(6, 10)]
            first = part[part["model"] == models[0]].sort_values("date")
            axis.plot(first["date"], first["obs"] / 1000, color="black", label="observed")
            axis.plot(first["date"], first["base"] / 1000, color="gray", linewidth=0.9, label="persistence")
            for model in models:
                forecast = part[part["model"] == model].sort_values("date")
                axis.plot(forecast["date"], forecast["pred"] / 1000, linewidth=1.1, label=model)
            if key.endswith("_outflow"):
                for field, label, style in CATEGORY_LINES:
                    axis.axhline(thresholds.loc[key.split("_")[0], field] / 1000, color="tab:red", linestyle=style,
                                 linewidth=0.8, label=label)
            axis.set_title(f"{key}, {year}, lead {lead}", fontsize=8)
            axis.set_ylabel("Flow (thousand cfs)")
            axis.tick_params(labelsize=7)
    axes[0, 0].legend(fontsize=6, ncol=2)
    figure.autofmt_xdate()
    save(figure, path)


def performance_diagram(category_scores: pd.DataFrame, path: Path, category_label: str) -> None:
    """POD against success ratio (1 - FAR) with CSI contours; one marker per model and lead, counts pooled."""
    figure, axis = plt.subplots(figsize=(5, 5))
    grid = np.linspace(0.01, 1, 100)
    ratio, pod = np.meshgrid(grid, grid)
    csi = 1 / (1 / ratio + 1 / pod - 1)
    axis.contour(ratio, pod, csi, levels=[0.2, 0.4, 0.6, 0.8], colors="lightgray", linewidths=0.8)
    for model, part in category_scores.groupby("model"):
        for lead, block in part.groupby("lead"):
            hits, misses, false_alarms = block["hits"].sum(), block["misses"].sum(), block["false_alarms"].sum()
            if hits + misses == 0:
                continue
            success_ratio = hits / (hits + false_alarms) if hits + false_alarms else 0
            axis.scatter(success_ratio, hits / (hits + misses), label=f"{model} lead {lead}", s=28)
    axis.plot([0, 1], [0, 1], color="gray", linewidth=0.8)
    axis.set(xlim=(0, 1), ylim=(0, 1), xlabel="Success ratio (1 - FAR)", ylabel="Probability of detection",
             title=f"{category_label} or above, 2022 and 2025 pooled")
    axis.legend(fontsize=5, ncol=2, loc="lower left")
    save(figure, path)


def interval_bars(table: pd.DataFrame, path: Path, title: str) -> None:
    """Bars of an estimated change with 95% intervals. Columns: label, estimate, low, high."""
    figure, axis = plt.subplots(figsize=(7, 0.35 * len(table) + 1.5))
    positions = np.arange(len(table))
    axis.barh(positions, table["estimate"], color="tab:blue", alpha=0.7)
    axis.errorbar(table["estimate"], positions, xerr=[table["estimate"] - table["low"], table["high"] - table["estimate"]],
                  fmt="none", ecolor="black", capsize=2, linewidth=0.8)
    axis.axvline(0, color="black", linewidth=1)
    axis.set_yticks(positions, table["label"], fontsize=7)
    axis.set(xlabel=title)
    save(figure, path)


def markdown_table(table: pd.DataFrame, digits: int = 2) -> str:
    """A pandas table as a GitHub markdown table."""
    shown = table.copy()
    for column in shown.columns:
        if pd.api.types.is_float_dtype(shown[column]):
            shown[column] = shown[column].map(lambda v: "" if pd.isna(v) else f"{v:.{digits}f}")
    header = "| " + " | ".join(map(str, shown.columns)) + " |"
    divider = "|" + "---|" * len(shown.columns)
    rows = ["| " + " | ".join(map(str, row)) + " |" for row in shown.itertuples(index=False)]
    return "\n".join([header, divider, *rows])


def pnse_confidence_intervals(frame: pd.DataFrame, models: list[str], resamples: int = 300) -> pd.DataFrame:
    """Block-bootstrap 95% interval of persistence-NSE per model, series, lead and primary year, monsoon only."""
    rows = []
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9]) & frame["fold_year"].isin(PRIMARY_YEARS)]
    for (model, series, lead, year), block in monsoon[monsoon["model"].isin(models)].groupby(
            ["model", "series", "lead", "fold_year"]):
        daily = block.set_index("date").sort_index()
        estimate, low, high = metrics.block_bootstrap_delta(
            daily, daily.assign(pred=daily["base"]), metrics.pnse_of_table, resamples=resamples)
        rows.append({"model": model, "series": series, "lead": lead, "fold_year": year,
                     "pnse": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)
