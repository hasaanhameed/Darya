"""Figures for the novel-methods experiments (X1 to X6). Run after the experiment scripts.

Run from this folder: python make_figures.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from x1b_nested_kriging import nested

RESULTS = Path(__file__).parent / "results"
FIG_DIR = RESULTS / "figures"
DERIVED = Path("C:/Darya/data/derived/novel_methods")


def correlogram_figure():
    """X1: pair correlations against distance, with single-exponential and nested fits."""
    pairs = pd.read_csv(RESULTS / "x1" / "pairs.csv")
    summary = pd.read_csv(RESULTS / "x1" / "ceiling_summary.csv", index_col=0)["value"]
    nested_params = pd.read_csv(RESULTS / "x1" / "nested_correlograms.csv")
    p = nested_params[["c_short", "l_short_km", "c_long", "l_long_km"]].mean().to_numpy()
    d = np.linspace(0, 500, 300)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    ax = axes[0]
    ax.scatter(pairs["distance_km"], pairs["corr"], s=4, alpha=0.25, color="#8c8c8c", label="gauge pairs")
    ax.plot(d, summary["fitted_corr_at_0km"] * np.exp(-d / summary["fitted_corr_length_km"]), color="#2b7bb9",
            lw=2, label="single exponential (used by kriging_ok)")
    ax.plot(d, nested(d, *p), color="#e07b39", lw=2, label="nested, two scales (X1b, mean of months)")
    ax.set_xlabel("distance between gauges (km)")
    ax.set_ylabel("correlation of daily rain")
    ax.set_xlim(0, 500)
    ax.legend()
    ax.set_title("Daily rain decorrelates fast at short range")
    ax = axes[1]
    by_distance = pd.read_csv(RESULTS / "x1" / "dependence_by_distance.csv")
    labels = by_distance["bin"].astype(str)
    x = np.arange(len(labels))
    for column, colour, label in [("corr", "#2b7bb9", "correlation"), ("chi_95", "#e07b39", "chi, top 5% monsoon days"),
                                  ("chi_99", "#c4458a", "chi, top 1% monsoon days")]:
        ax.plot(x, by_distance[column], marker="o", color=colour, label=label)
    ax.set_xticks(x, labels, rotation=45, ha="right")
    ax.set_xlabel("distance bin (km)")
    ax.set_ylabel("median over gauge pairs")
    ax.set_title("Heavy rain is shared over shorter distances")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "x1_correlograms.png", dpi=120)


def window_figure():
    windows = pd.read_csv(RESULTS / "x1" / "skill_by_window.csv")
    summary = pd.read_csv(RESULTS / "x1" / "ceiling_summary.csv", index_col=0)["value"]
    fig, ax = plt.subplots(figsize=(6, 4))
    for model, colour in [("kriging_ok", "#2b7bb9"), ("idw_p2", "#8c8c8c"), ("lightgbm_mm", "#e07b39")]:
        part = windows[windows["model"] == model]
        ax.plot(part["window_days"], part["r"], marker="o", color=colour, label=model)
    ax.axhline(summary["ceiling_r_from_close_pairs"], color="black", ls="--",
               label="daily ceiling from gauges < 5 km apart")
    ax.set_xscale("log")
    ax.set_xticks([1, 3, 5, 10, 30], ["1", "3", "5", "10", "30"])
    ax.set_xlabel("totals over this many days")
    ax.set_ylabel("correlation with the hidden gauge")
    ax.set_title("Virtual-gauge skill against accumulation window")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "x1_skill_by_window.png", dpi=120)


def rule_figure():
    for name, title in [("rule_curves.csv", "per gauge"), ("rule_curves_declustered.csv", "declustered (per area)")]:
        path = RESULTS / "x2" / name
        if not path.exists():
            continue
        curves = pd.read_csv(path)
        curves = curves[curves["added"] <= 16]
        fig, ax = plt.subplots(figsize=(6, 4))
        for rule, colour in [("random", "#8c8c8c"), ("farthest", "#2b7bb9"), ("max_variance", "#c4458a"),
                             ("a_optimal", "#e07b39")]:
            part = curves[curves["rule_group"] == rule]
            ax.plot(part["added"], part["mean"], marker="o", color=colour, label=rule)
            ax.fill_between(part["added"], part["min"], part["max"], color=colour, alpha=0.12)
        ax.set_xlabel("gauges added from the candidate fold")
        ax.set_ylabel("RMSE gain at evaluation gauges (mm/day)")
        ax.set_title(f"Where to add gauges: {title}")
        ax.legend()
        fig.tight_layout()
        fig.savefig(FIG_DIR / f"x2_{name.replace('.csv', '.png')}", dpi=120)


def network_map():
    stations = pd.read_csv("C:/Darya/data/derived/virtual_sensors/pmd_stations.csv").set_index("id")
    value = pd.read_csv(RESULTS / "x2" / "gauge_value.csv")
    sites = pd.read_csv(RESULTS / "x2" / "suggested_sites.csv")
    value = value.join(stations[["lat", "lon"]], on="station_id")
    fig, ax = plt.subplots(figsize=(7, 7))
    sc = ax.scatter(value["lon"], value["lat"], c=np.log10(value["variance_increase_if_removed"]), cmap="viridis",
                    s=30, edgecolor="black", linewidth=0.3)
    fig.colorbar(sc, ax=ax, label="log10 kriging variance added if this gauge were removed")
    ax.scatter(sites["lon"], sites["lat"], marker="*", s=220, color="#e07b39", edgecolor="black",
               label="suggested new sites (A-optimal, monsoon)")
    for i, row in sites.iterrows():
        ax.annotate(str(i + 1), (row["lon"], row["lat"]), xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_title("PMD network: gauge value and suggested sites")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "x2_network_map.png", dpi=120)


def rating_figure():
    path = DERIVED / "x3_scenes_with_predictions.csv"
    if not path.exists():
        return
    scenes = pd.read_csv(path)
    reaches = ["chashma_taunsa", "jinnah_chashma", "mangla_rasul", "tarbela_ghazi_barotha"]
    fig, axes = plt.subplots(1, len(reaches), figsize=(16, 4))
    for ax, reach in zip(axes, reaches):
        part = scenes[scenes["reach"] == reach]
        ax.scatter(part["flow_cfs"] / 1000, part["area_km2"], s=10, color="#2b7bb9")
        ax.set_xlabel("measured flow (1000 cfs)")
        ax.set_ylabel("Sentinel-1 water area (km²)")
        ax.set_title(f"{reach} ({part['kind'].iloc[0]})")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "x3_rating_curves.png", dpi=120)


def coverage_figure():
    scores = pd.read_csv(RESULTS / "x6" / "interval_scores.csv")
    scores = scores[scores["level"] == 0.8]
    order = ["gaussian", "static_conformal", "same_day_conformal", "same_day_week", "static_mondrian", "week_mondrian"]
    scores = scores.set_index("method").loc[order]
    x = np.arange(len(order))
    fig, ax = plt.subplots(figsize=(9, 4))
    for i, (column, label, colour) in enumerate([("coverage", "all days", "#8c8c8c"),
                                                 ("coverage_wet", "wet (>= 1 mm)", "#2b7bb9"),
                                                 ("coverage_heavy20", "heavy (>= 20 mm)", "#e07b39")]):
        ax.bar(x + (i - 1) * 0.27, scores[column], width=0.27, label=label, color=colour)
    ax.axhline(0.8, color="black", ls="--", lw=1)
    ax.set_xticks(x, order, rotation=20)
    ax.set_ylabel("share of hidden-gauge readings inside the 80% range")
    ax.set_title("Rain virtual-gauge ranges: coverage on 2010-2015, unseen gauges")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "x6_coverage.png", dpi=120)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    correlogram_figure()
    window_figure()
    rule_figure()
    network_map()
    rating_figure()
    coverage_figure()
    print(sorted(p.name for p in FIG_DIR.glob("*.png")))


if __name__ == "__main__":
    main()
