"""Bet 1: 19-node flood-season leaderboard (persistence, climatology, own-lag ridge, graph ridge, graph kernel ridge).

Writes results/bet1_leaderboard.csv, results/bet1_graph_vs_own.csv and the forecasts other bets reuse
(C:/Darya/data/derived/ffc_benchmark/forecasts_bet1.csv).

Run: python experiments/ffc_benchmark/run_bet1_leaderboard.py
"""

from pathlib import Path

import pandas as pd

from benchmark_data import CACHE_DIR, load_edges, load_ffc_panel, measured_nodes, release_column, upstream_nodes
from benchmark_models import (block_bootstrap_difference, build_design, climatology_predict, kernel_ridge,
                              loso_predict, pnse, ridge)

RESULTS = Path(__file__).parent / "results"
LEADS = [1, 2, 3, 5]


def well_covered(panel, nodes):
    return [n for n in nodes if panel[f"{n}_inflow"].notna().mean() > 0.8]


def main():
    RESULTS.mkdir(exist_ok=True)
    panel, edges = load_ffc_panel(), load_edges()
    nodes = measured_nodes(panel)
    inputs_ok = well_covered(panel, nodes)
    scores, tests, forecasts = [], [], []
    for node in nodes:
        target = f"{node}_inflow"
        ups = upstream_nodes(node, edges, inputs_ok, hops=1)
        up_cols = [release_column(panel, u) for u in ups]
        for lead in LEADS:
            X_own, y, pers, truth, season = build_design(panel, target, lead, [target], [])
            X_graph, *_ = build_design(panel, target, lead, [target], up_cols)
            common = X_own.index.intersection(X_graph.index)
            X_own, X_graph = X_own.loc[common], X_graph.loc[common]
            y, pers, truth, season = y.loc[common], pers.loc[common], truth.loc[common], season.loc[common]
            preds = {
                "persistence": pers,
                "climatology": climatology_predict(panel, target, common, season),
                "ridge_own": loso_predict(X_own, y, season, ridge),
                "ridge_graph": loso_predict(X_graph, y, season, ridge) if up_cols else None,
                "kernel_ridge_graph": loso_predict(X_graph, y, season, kernel_ridge),
            }
            if preds["ridge_graph"] is None:
                preds["ridge_graph"] = preds["ridge_own"]
            for model, pred in preds.items():
                scores.append({"node": node, "lead": lead, "model": model, "pnse": pnse(pred, truth, pers),
                               "days": int(pred.notna().sum())})
            if up_cols:
                d, lo, hi = block_bootstrap_difference(preds["ridge_graph"], preds["ridge_own"], truth, pers)
                tests.append({"node": node, "lead": lead, "upstream": "+".join(ups), "graph_minus_own": d,
                              "ci_low": lo, "ci_high": hi, "clearly_better": lo > 0})
            frame = pd.DataFrame({"day": common, "node": node, "lead": lead, "season": season.values,
                                  "truth_cfs": truth.values, "persistence_cfs": pers.values,
                                  "ridge_own_cfs": preds["ridge_own"].values,
                                  "ridge_graph_cfs": preds["ridge_graph"].values,
                                  "kernel_ridge_graph_cfs": preds["kernel_ridge_graph"].values})
            forecasts.append(frame)
            print(node, lead, {m: round(s["pnse"], 2) for m, s in zip(preds, scores[-len(preds):])}, flush=True)
    pd.DataFrame(scores).to_csv(RESULTS / "bet1_leaderboard.csv", index=False)
    pd.DataFrame(tests).to_csv(RESULTS / "bet1_graph_vs_own.csv", index=False)
    pd.concat(forecasts).to_csv(CACHE_DIR / "forecasts_bet1.csv", index=False)


if __name__ == "__main__":
    main()
