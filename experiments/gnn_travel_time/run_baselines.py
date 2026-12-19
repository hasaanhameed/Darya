"""Ridge baselines for the GNN bet, built with the FFC benchmark's own code.

- ridge_up1: 1 hop of upstream gauges, 7 lags (benchmark bet 1); used for G1.
- ridge_up2: 2 hops, 10 lags (benchmark bet 2); used for G2.
- ridge_up1_glofas: ridge_up1 plus GloFAS lags 1-3 (benchmark bet 5, realistic), 2015-2023 only.

Run: python experiments/gnn_travel_time/run_baselines.py
Writes C:/Darya/data/derived/gnn_travel_time/baselines.csv (one row per node, lead and target day).
"""

import pandas as pd

from gnn_data import RiverData
from benchmark_data import load_edges, load_glofas_cfs, log_flow, release_column, upstream_nodes
from benchmark_models import build_design, loso_predict, ridge
from run_gnn import OUT_DIR

LEADS = [1, 2, 3, 5]


def main():
    data = RiverData()
    panel, edges = data.panel, load_edges()
    inputs_ok = [n for n in data.nodes if panel[f"{n}_inflow"].notna().mean() > 0.8]
    glofas = load_glofas_cfs(panel)
    recent = panel[panel.season >= 2015].copy()
    frames = []
    for node in data.nodes:
        target = f"{node}_inflow"
        up1 = [release_column(panel, u) for u in upstream_nodes(node, edges, inputs_ok, hops=1)]
        up2 = [release_column(panel, u) for u in upstream_nodes(node, edges, inputs_ok, hops=2)]
        for lead in LEADS:
            X, y, pers, truth, season = build_design(panel, target, lead, [target], up1)
            out = pd.DataFrame({"truth_cfs": truth, "persistence_cfs": pers, "season": season})
            out["ridge_up1_cfs"] = loso_predict(X, y, season, ridge)
            X2, y2, _, _, season2 = build_design(panel, target, lead, [target], up2, own_lags=10, upstream_lags=10)
            out = out.join(loso_predict(X2, y2, season2, ridge).rename("ridge_up2_cfs"), how="outer")
            g = log_flow(glofas.loc[recent.index, node]).groupby(recent.season)
            extra = pd.DataFrame({f"glofas_lag{j}": g.shift(lead + j - 1) for j in (1, 2, 3)}, index=recent.index)
            X3, y3, _, _, season3 = build_design(recent, target, lead, [target], up1, extra=extra)
            seasons3 = sorted(season3.unique())
            out = out.join(loso_predict(X3, y3, season3, ridge, seasons=seasons3).rename("ridge_up1_glofas_cfs"),
                           how="left")
            out["node"], out["lead"] = node, lead
            frames.append(out.rename_axis("day").reset_index())
            print(node, lead, flush=True)
    table = pd.concat(frames).drop(columns=["truth_cfs", "persistence_cfs", "season"])  # scoring rebuilds these
    table.to_csv(OUT_DIR / "baselines.csv", index=False)


if __name__ == "__main__":
    main()
