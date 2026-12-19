"""Figures that are specific to E7 (the standard ones are in reporting.py)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from app.forecast.reporting import PRIMARY_YEARS, save

COLORS = {"headwater": "tab:green", "main_stem_jinnah": "tab:orange", "main_stem_chashma": "tab:red"}


def gain_fade_by_cascade(gains: pd.DataFrame, path: Path, cascade: list[str], rungs: dict[str, str]) -> None:
    """Gain against the open loop (share of its error removed) by lead for each series along the cascade.

    `rungs` maps a model name to a line style. One panel per primary year.
    """
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    colours = dict(zip(cascade, ["tab:green", "tab:orange", "tab:red"]))
    for axis, year in zip(axes, PRIMARY_YEARS):
        for model, style in rungs.items():
            for series in cascade:
                part = gains[(gains["model"] == model) & (gains["series"] == series) & (gains["fold_year"] == year)]
                if part.empty:
                    continue
                axis.plot(part["lead"], part["skill_vs_open_loop"], style, marker="o", color=colours[series],
                          label=f"{series.replace('_outflow', '')}: {model.replace('e7_', '')}")
        axis.axhline(0, color="black", linewidth=1)
        axis.set_title(f"{year}, monsoon")
        axis.set_xlabel("Lead (days)")
    axes[0].set_ylabel("Assimilation gain: share of open-loop error removed")
    axes[0].set_ylim(-0.5, 1)
    axes[1].legend(fontsize=6, loc="upper right")
    save(figure, path)


def rolling_monitor_plot(monitors: dict[int, pd.DataFrame], path: Path, series: str, lead: int) -> None:
    """The open-loop twin's rolling error and the rolling assimilation gain, as Darya could monitor them."""
    figure, axes = plt.subplots(2, len(monitors), figsize=(5.5 * len(monitors), 5), sharex="col", squeeze=False)
    for column, (year, monitor) in enumerate(monitors.items()):
        axes[0, column].plot(monitor.index, monitor["open_loop_rmse_percent_of_mean_flow"], color="tab:blue")
        axes[0, column].set_title(f"{series}, lead {lead}, {year}")
        axes[0, column].set_ylabel("Open-loop RMSE, 30 d (% of mean)")
        axes[1, column].plot(monitor.index, monitor["rolling_skill_vs_open_loop"], color="tab:red")
        axes[1, column].axhline(0, color="black", linewidth=1)
        axes[1, column].set_ylabel("Rolling gain, 30 d")
        axes[1, column].set_ylim(-1, 1)
        axes[1, column].tick_params(axis="x", labelsize=7)
    figure.autofmt_xdate()
    save(figure, path)
