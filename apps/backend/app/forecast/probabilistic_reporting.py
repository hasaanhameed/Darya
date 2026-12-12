"""Figures of E6. Simple plots, labelled axes with units, one message each (plan section 3)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.forecast.probabilistic_evaluation import PIT_BINS
from app.forecast.probabilistic_forecast import ProbForecast
from app.forecast.reference_tables import read_ffc_thresholds
from app.forecast.reporting import GROUP_ORDER, LINE_STYLES, PRIMARY_YEARS, save

SUBSETS = [("all", "all days"), ("ge_low", "observed >= FFC Low"), ("ge_medium", "observed >= FFC Medium")]


def coverage_bars(coverage: pd.DataFrame, intervals: pd.DataFrame, models: list[str], path: Path) -> None:
    """Coverage of the 80% and 95% intervals on all days and on days at or above FFC Low and Medium (outflow series, monsoon)."""
    figure, axes = plt.subplots(len(PRIMARY_YEARS), 2, figsize=(11, 7), sharey=True)
    part = coverage[(coverage["set"] == "outflow series") & (coverage["period"] == "monsoon")]
    width = 0.8 / len(models)
    for row, year in enumerate(PRIMARY_YEARS):
        for column, nominal in enumerate((80, 95)):
            axis = axes[row, column]
            for number, model in enumerate(models):
                heights, errors, counts = [], [], []
                for subset, _ in SUBSETS:
                    cell = part[(part["model"] == model) & (part["fold_year"] == year) & (part["nominal"] == nominal)
                                & (part["subset"] == subset)]
                    heights.append(cell["coverage"].iloc[0] if len(cell) else np.nan)
                    counts.append(int(cell["n"].iloc[0]) if len(cell) else 0)
                    bounds = intervals[(intervals["model"] == model) & (intervals["fold_year"] == year) & (intervals["period"] == "monsoon")
                                       & (intervals["nominal"] == nominal) & (intervals["subset"] == subset)]
                    errors.append((max(0.0, heights[-1] - bounds["ci_low"].iloc[0]), max(0.0, bounds["ci_high"].iloc[0] - heights[-1]))
                                  if len(bounds) and subset != "all" else (0, 0))
                positions = np.arange(len(SUBSETS)) + number * width
                axis.bar(positions, heights, width, label=model)
                axis.errorbar(positions, heights, yerr=np.array(errors).T, fmt="none", ecolor="black", capsize=1.5, linewidth=0.7)
            axis.axhline(nominal / 100, color="black", linestyle="--", linewidth=1)
            axis.set_xticks(np.arange(len(SUBSETS)) + 0.4 - width / 2,
                            [f"{label}\nn={counts[i]}" for i, (_, label) in enumerate(SUBSETS)], fontsize=7)
            axis.set_title(f"{nominal}% interval, {year}", fontsize=9)
            axis.set_ylim(0, 1.05)
    axes[0, 0].set_ylabel("Share of observations inside the interval")
    axes[1, 0].set_ylabel("Share of observations inside the interval")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, fontsize=7, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.04))
    figure.suptitle("Interval coverage, outflow series pooled, monsoon (dashed: nominal; whiskers: 95% block-bootstrap interval; n = forecasts)", fontsize=8)
    save(figure, path)


def pit_histograms(pit: pd.DataFrame, models: list[str], path: Path) -> None:
    """PIT histograms (monsoon). A flat histogram at 0.1 per bin is calibrated; a U shape is too narrow, a hump too wide."""
    figure, axes = plt.subplots(len(models), len(PRIMARY_YEARS), figsize=(7, 2.4 * len(models)), sharey=True, squeeze=False)
    figure.subplots_adjust(hspace=0.7)
    for row, model in enumerate(models):
        for column, year in enumerate(PRIMARY_YEARS):
            part = pit[(pit["model"] == model) & (pit["fold_year"] == year) & (pit["period"] == "monsoon")]
            counts = part.groupby("pit_bin")["n"].sum().reindex(range(PIT_BINS), fill_value=0)
            axes[row, column].bar(np.arange(PIT_BINS) / PIT_BINS + 0.05, counts / max(counts.sum(), 1), width=0.09)
            axes[row, column].axhline(1 / PIT_BINS, color="black", linestyle="--", linewidth=0.8)
            axes[row, column].set_title(f"{model}, {year}", fontsize=8)
            axes[row, column].tick_params(labelsize=7)
    axes[-1, 0].set_xlabel("PIT value")
    axes[-1, 1].set_xlabel("PIT value")
    axes[0, 0].set_ylabel("Share of forecasts")
    save(figure, path)


def reliability_diagram(reliability: pd.DataFrame, models: list[str], path: Path) -> None:
    """Forecast probability against observed frequency for 'flow at or above FFC Low / Medium' (2022 and 2025 pooled, monsoon)."""
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.6))
    for axis, category in zip(axes, ("low", "medium")):
        for model in models:
            part = reliability[(reliability["model"] == model) & (reliability["category"] == category)
                               & (reliability["period"] == "monsoon") & reliability["fold_year"].isin(PRIMARY_YEARS)]
            part = part.groupby("probability_bin")[["n", "probability_sum", "events"]].sum()
            part = part[part["n"] > 0]
            axis.plot(part["probability_sum"] / part["n"], part["events"] / part["n"], marker="o", markersize=3, linewidth=0.9, label=model)
        axis.plot([0, 1], [0, 1], color="black", linewidth=0.8)
        axis.set(xlabel=f"Forecast probability of flow >= FFC {category.title()}", ylabel="Observed frequency",
                 title=f"FFC {category.title()}", xlim=(0, 1), ylim=(0, 1))
    axes[0].legend(fontsize=7)
    save(figure, path)


def crpss_vs_lead(skill: pd.DataFrame, models: list[str], path: Path, period: str = "monsoon") -> None:
    """CRPS skill against 'persistence with climatological spread' (0 = equal to it), mean over the series of each group."""
    data = skill[(skill["period"] == period) & skill["model"].isin(models)]
    figure, axes = plt.subplots(1, len(GROUP_ORDER), figsize=(4.2 * len(GROUP_ORDER), 3.6), sharey=True)
    for axis, group in zip(axes, GROUP_ORDER):
        for model in models:
            for year in PRIMARY_YEARS:
                part = data[(data["model"] == model) & (data["group"] == group) & (data["fold_year"] == year)].sort_values("lead")
                axis.plot(part["lead"], part["crpss"], LINE_STYLES[year], marker="o", label=f"{model} {year}")
        axis.axhline(0, color="black", linewidth=1)
        axis.set_title(group.replace("_", " "))
        axis.set_xlabel("Lead (days)")
        axis.set_xticks([1, 2, 3])
    axes[0].set_ylabel("CRPS skill vs persistence + climatological spread")
    axes[-1].legend(fontsize=5, loc="lower left")
    save(figure, path)


def interval_hydrographs(adaptive: ProbForecast, raw: ProbForecast, series: list[str], path: Path, lead: int = 2) -> None:
    """Observed flow, persistence and the adaptive 80% and 95% intervals, with FFC Low and Medium lines (lead 2, June-October)."""
    thresholds = read_ffc_thresholds().set_index("node_id")
    figure, axes = plt.subplots(len(series), len(PRIMARY_YEARS), figsize=(11, 2.6 * len(series)), squeeze=False)
    for row, key in enumerate(series):
        for column, year in enumerate(PRIMARY_YEARS):
            axis = axes[row, column]
            chosen = ((adaptive.meta["series"] == key) & (adaptive.meta["lead"] == lead) & (adaptive.meta["fold_year"] == year)
                      & adaptive.meta["date"].dt.month.between(6, 10)).to_numpy()
            order = np.argsort(adaptive.meta["date"].to_numpy()[chosen])
            meta = adaptive.meta[chosen].iloc[order]
            for nominal, shade in ((0.95, 0.2), (0.8, 0.4)):
                low, high = (bound[chosen][order] / 1000 for bound in adaptive.intervals[nominal])
                axis.fill_between(meta["date"], low, high, color="tab:blue", alpha=shade, linewidth=0,
                                  label=f"{int(nominal * 100)}% interval (AgACI)")
            axis.plot(meta["date"], meta["obs"] / 1000, color="black", linewidth=1, label="observed")
            axis.plot(meta["date"], meta["base"] / 1000, color="gray", linewidth=0.8, label="persistence")
            if key.endswith("_outflow"):
                for field, label, style in (("low_cfs", "FFC Low", ":"), ("medium_cfs", "FFC Medium", "--")):
                    axis.axhline(thresholds.loc[key.split("_")[0], field] / 1000, color="tab:red", linestyle=style, linewidth=0.8, label=label)
            axis.set_title(f"{key}, {year}, lead {lead}", fontsize=8)
            axis.set_ylabel("Flow (thousand cfs)")
            axis.tick_params(labelsize=7)
    axes[0, 0].legend(fontsize=6, ncol=2)
    figure.autofmt_xdate()
    save(figure, path)


def rolling_coverage(forecasts: list[ProbForecast], path: Path, window_days: int = 21) -> None:
    """Share of the 80% interval hits over the last 21 days, Jinnah and Chashma outflow (all leads) pooled."""
    figure, axes = plt.subplots(1, len(PRIMARY_YEARS), figsize=(11, 3.4), sharey=True)
    for axis, year in zip(axes, PRIMARY_YEARS):
        for forecast in forecasts:
            chosen = (forecast.meta["series"].isin(["jinnah_outflow", "chashma_outflow"]) & (forecast.meta["fold_year"] == year)).to_numpy()
            low, high = (bound[chosen] for bound in forecast.intervals[0.8])
            hit = pd.Series(((forecast.meta["obs"].to_numpy()[chosen] >= low) & (forecast.meta["obs"].to_numpy()[chosen] <= high)).astype(float),
                            index=forecast.meta["date"][chosen])
            daily = hit.groupby(level=0).mean().sort_index()
            axis.plot(daily.index, daily.rolling(window_days, min_periods=10).mean(), label=forecast.model, linewidth=1.1)
        axis.axhline(0.8, color="black", linestyle="--", linewidth=0.8)
        axis.set_title(f"{year}", fontsize=9)
        axis.set_ylabel("Rolling coverage of the 80% interval")
        axis.set_ylim(0, 1.05)
    axes[0].legend(fontsize=7, loc="lower left")
    figure.autofmt_xdate()
    save(figure, path)
