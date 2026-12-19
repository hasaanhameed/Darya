"""Figures and summary tables for the virtual-sensor report.

Run after the runners and score_rain.py: python make_figures.py
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from rain_data import PRED_DIR, RESULTS_DIR, load_predictions, load_rain_data
from rain_metrics import categorical_scores, per_station_nse, score

FIG_DIR = RESULTS_DIR / "figures"
FAMILY = {
    "classic": ["nearest", "idw_p1", "idw_p2", "idw_p3", "cai_idw", "kriging_ok", "rbf_tps"],
    "ml": ["ridge", "knn", "svr", "random_forest", "extra_trees", "hist_gbm", "lightgbm_sqrt", "lightgbm_mm",
           "lightgbm_tweedie", "lightgbm_hurdle"],
    "dl": ["mlp", "deepsets", "neighbour_attention", "neighbour_attention_hurdle", "ft_transformer"],
    "gnn": ["gcn_gaussian", "graph_transformer_knn", "graph_transformer_full"],
    "ensemble": ["ensemble_mean", "ensemble_stack"],
}
COLOURS = {"classic": "#8c8c8c", "ml": "#2b7bb9", "dl": "#e07b39", "gnn": "#c4458a", "ensemble": "#2a9d5c"}


def family_of(name):
    return next((f for f, names in FAMILY.items() if name in names), "classic")


def leaderboard_figure(board):
    board = board.sort_values("rmse_mm", ascending=False)
    fig, axes = plt.subplots(1, 3, figsize=(15, 0.32 * len(board) + 1.5), sharey=True)
    colours = [COLOURS[family_of(m)] for m in board["model"]]
    for ax, col, label in zip(axes, ["rmse_mm", "heavy20_csi", "kge"],
                              ["RMSE (mm/day), lower is better", "CSI for rain >= 20 mm, higher is better",
                               "KGE, higher is better"]):
        ax.barh(board["model"], board[col], color=colours)
        ax.set_xlabel(label)
        ax.grid(axis="x", alpha=0.3)
    axes[0].set_xlim(board["rmse_mm"].min() * 0.9, board["rmse_mm"].max() * 1.02)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in COLOURS.values()]
    fig.legend(handles, COLOURS.keys(), loc="lower center", ncol=5)
    fig.suptitle("Rain virtual gauges: unseen stations, 2010-2015")
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(FIG_DIR / "rain_leaderboard.png", dpi=120)


def distance_figure(models):
    data = load_rain_data()
    rows = []
    for name in models:
        frame = load_predictions(name)
        # distance from each scored station to its nearest visible station in that fold
        sid = {s: i for i, s in enumerate(data.station_ids)}
        nearest = {}
        for fold in range(5):
            vis = data.visible_stations(fold)
            for s in np.flatnonzero(data.fold_of_station == fold):
                nearest[data.station_ids[s]] = data.distance_km[s, vis].min()
        frame["nearest_km"] = frame["station_id"].map(nearest)
        frame["bin"] = pd.cut(frame["nearest_km"], [0, 25, 50, 75, 100, 150, 400])
        for b, part in frame.groupby("bin", observed=True):
            rows.append({"model": name, "bin": str(b), "rmse": np.sqrt(np.mean((part.pred_mm - part.obs_mm) ** 2)),
                         "r": np.corrcoef(part.obs_mm, part.pred_mm)[0, 1], "n": len(part)})
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS_DIR / "rain_skill_by_distance.csv", index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    for name, part in table.groupby("model"):
        ax.plot(part["bin"], part["r"], marker="o", label=name)
    ax.set_xlabel("distance to nearest working gauge (km)")
    ax.set_ylabel("correlation with observed daily rain")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "rain_skill_by_distance.png", dpi=120)


def variant_figures(board_all):
    density = []
    for variant, frac in [("thin25", 0.25), ("thin50", 0.5), ("thin75", 0.75), ("", 1.0)]:
        for model in ["idw_p2", "kriging_ok", "lightgbm_hurdle", "lightgbm_sqrt", "neighbour_attention",
                      "graph_transformer_knn"]:
            name = f"{model}@{variant}" if variant else model
            row = board_all[board_all["model"] == name]
            if len(row):
                density.append({"model": model, "kept": frac, "rmse": row["rmse_mm"].iloc[0],
                                "r": row["r"].iloc[0], "heavy20_csi": row["heavy20_csi"].iloc[0]})
    if density:
        table = pd.DataFrame(density)
        table.to_csv(RESULTS_DIR / "rain_density.csv", index=False)
        fig, axes = plt.subplots(1, 2, figsize=(11, 4))
        for name, part in table.groupby("model"):
            axes[0].plot(part["kept"] * 100, part["r"], marker="o", label=name)
            axes[1].plot(part["kept"] * 100, part["heavy20_csi"], marker="o", label=name)
        axes[0].set_ylabel("correlation")
        axes[1].set_ylabel("CSI, rain >= 20 mm")
        for ax in axes:
            ax.set_xlabel("% of gauges kept in the network")
            ax.grid(alpha=0.3)
        axes[0].legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / "rain_density.png", dpi=120)


def station_map(best):
    data = load_rain_data()
    nse = per_station_nse(load_predictions(best))
    idx = [list(data.station_ids).index(s) for s in nse.index]
    fig, ax = plt.subplots(figsize=(7, 7))
    sc = ax.scatter(data.lon[idx], data.lat[idx], c=nse.clip(-0.2, 1), cmap="RdYlBu", s=45, edgecolor="k",
                    vmin=-0.2, vmax=0.8)
    plt.colorbar(sc, label=f"NSE of daily rain, {best} (unseen station)")
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_title("Where virtual rain gauges work (2010-2015)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "rain_station_map.png", dpi=120)


def flood_2010_series(best):
    frames = {m: load_predictions(m) for m in [best, "idw_p2"]}
    base = frames[best]
    window = base[(base.date >= "2010-07-15") & (base.date <= "2010-08-20")]
    top = window.groupby("station_id").obs_mm.sum().sort_values(ascending=False).index[:4]
    fig, axes = plt.subplots(len(top), 1, figsize=(10, 2.4 * len(top)), sharex=True)
    for ax, station in zip(axes, top):
        part = window[window.station_id == station].sort_values("date")
        ax.bar(part.date, part.obs_mm, color="#bbbbbb", label="observed")
        for m, colour in [(best, "#c4458a"), ("idw_p2", "#2b7bb9")]:
            p = frames[m]
            p = p[(p.station_id == station) & p.date.isin(part.date)].sort_values("date")
            ax.plot(p.date, p.pred_mm, color=colour, label=m)
        ax.set_ylabel("mm/day")
        ax.set_title(f"{station} (never seen by the model)", fontsize=9)
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "rain_flood2010.png", dpi=120)


def flow_figures():
    for experiment, group in [("b1", "station"), ("b2", "station"), ("b3", "node")]:
        path = RESULTS_DIR / f"flow_{experiment}_by_{group}.csv"
        if not path.exists():
            continue
        table = pd.read_csv(path)
        order = table.groupby("model")["nse"].median().sort_values().index
        fig, ax = plt.subplots(figsize=(8, 0.35 * len(order) + 1.2))
        data = [table.loc[table.model == m, "nse"].clip(lower=-1) for m in order]
        ax.boxplot(data, vert=False, tick_labels=order)
        ax.set_xlabel(f"NSE per {group} (clipped at -1)")
        ax.axvline(0, color="k", lw=0.5)
        ax.set_title({"b1": "B1: rebuild a dark WAPDA gauge", "b2": "B2: fully ungauged WAPDA station",
                      "b3": "B3: GloFAS at a held-out river node"}[experiment])
        fig.tight_layout()
        fig.savefig(FIG_DIR / f"flow_{experiment}.png", dpi=120)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    board_all = pd.read_csv(RESULTS_DIR / "rain_leaderboard.csv")
    main_board = board_all[~board_all["model"].str.contains("@|_seed", regex=True)]
    leaderboard_figure(main_board)
    best = main_board.sort_values("rmse_mm")["model"].iloc[0]
    variant_figures(board_all)
    distance_figure(["nearest", "idw_p2", "kriging_ok", best])
    station_map(best)
    flood_2010_series(best)
    flow_figures()
    print("best rain model:", best)


if __name__ == "__main__":
    main()
