"""Scores the GNN bet against PLAN.md: G1-G4 verdicts, the full leaderboard, learned delays and the delay chart.

Needs run_gnn.py (both variants) and run_baselines.py. Run: python experiments/gnn_travel_time/score_gnn.py
"""

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

from gnn_data import MAIN_STEM, RiverData
from run_gnn import OUT_DIR

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS = Path(__file__).parent / "results"
LEADS = [1, 2, 3, 5]
SEEDS = [0, 1, 2, 3, 4]
TERCILES = ["low", "middle", "high"]


def pnse(pred, truth, pers):
    return 1 - ((pred - truth) ** 2).sum() / ((pers - truth) ** 2).sum()


def load_forecasts(data, variant):
    files = sorted((OUT_DIR / variant).glob("forecasts_seed*.csv"))
    gnn = pd.concat(pd.read_csv(f, parse_dates=["day"]) for f in files)
    wide = gnn.pivot_table(index=["day", "node", "lead"], columns="seed", values="gnn_cfs")
    wide.columns = [f"gnn_seed{s}" for s in wide.columns]
    wide = wide.reset_index()
    wide = wide[wide.lead.isin(LEADS)]
    panel = data.panel
    wide["season"] = wide.day.dt.year
    wide["truth_cfs"] = [panel.at[d, f"{n}_inflow"] for d, n in zip(wide.day, wide.node)]
    previous = wide.day - pd.to_timedelta(wide.lead, unit="D")
    wide["persistence_cfs"] = [panel.at[d, f"{n}_inflow"] if d in panel.index and d.year == s else np.nan
                               for d, n, s in zip(previous, wide.node, wide.season)]
    return wide.dropna(subset=["truth_cfs", "persistence_cfs"])


def seed_columns(frame):
    return [c for c in frame.columns if c.startswith("gnn_seed")]


def compare(frame, baseline, rows=None):
    """Per node and lead: baseline pNSE and per-seed GNN pNSE on days both have a forecast."""
    out = []
    for (node, lead), g in frame.groupby(["node", "lead"]):
        if rows is not None:
            g = g[rows.loc[g.index]]
        g = g.dropna(subset=[baseline] + seed_columns(g))
        if len(g) < 10:
            continue
        seeds = [pnse(g[c], g.truth_cfs, g.persistence_cfs) for c in seed_columns(g)]
        ensemble = g[seed_columns(g)].mean(axis=1)
        out.append({"node": node, "lead": lead, "days": len(g), "baseline": baseline,
                    "baseline_pnse": pnse(g[baseline], g.truth_cfs, g.persistence_cfs),
                    "gnn_pnse_mean": np.mean(seeds), "gnn_pnse_min": np.min(seeds), "gnn_pnse_max": np.max(seeds),
                    "gnn_ensemble_pnse": pnse(ensemble, g.truth_cfs, g.persistence_cfs),
                    **{f"gnn_pnse_seed{i}": v for i, v in enumerate(seeds)}})
    return pd.DataFrame(out)


def g1(table):
    rows, passed = [], False
    for lead, g in table.groupby("lead"):
        base = g.baseline_pnse.median()
        diffs = [g[f"gnn_pnse_seed{s}"].median() - base for s in SEEDS]
        ok = np.mean(diffs) >= 0.05 and np.min(diffs) > 0
        passed |= ok and lead in (2, 3)
        rows.append({"lead": lead, "ridge_median": base, "gnn_median_mean": base + np.mean(diffs),
                     "diff_mean": np.mean(diffs), "diff_min": np.min(diffs), "diff_max": np.max(diffs),
                     "meets_bar": ok})
    return pd.DataFrame(rows), passed


def delay_tables(data, variant):
    """Per seed and edge: delay profile averaged over folds; peak lag and expected delay by tercile."""
    rows = []
    for seed in SEEDS:
        files = sorted((OUT_DIR / variant).glob(f"delays_seed{seed}_*.npy"))
        stack = np.stack([np.load(f) for f in files])  # [folds, edges, terciles, lags]
        for e, edge in enumerate(data.edges.itertuples()):
            profile = stack[:, e].mean(axis=(0, 1))
            fold_peaks = stack[:, e].mean(axis=1).argmax(axis=1)
            row = {"seed": seed, "upstream": edge.upstream, "downstream": edge.downstream,
                   "published_days": edge.published_days, "peak_lag": int(profile.argmax()),
                   "peak_weight": float(profile.max()),  # 1/6 = 0.167 means no preferred lag at all
                   "expected_delay": float((profile * np.arange(len(profile))).sum()),
                   "folds_agreeing_with_peak": int((fold_peaks == profile.argmax()).sum()), "folds": len(files),
                   **{f"weight_lag{d}": float(w) for d, w in enumerate(profile)}}
            for t, name in enumerate(TERCILES):
                tp = stack[:, e, t].mean(axis=0)
                row[f"expected_delay_{name}"] = float((tp * np.arange(len(tp))).sum())
                row[f"peak_lag_{name}"] = int(tp.argmax())
            rows.append(row)
    per_seed = pd.DataFrame(rows)
    summary = []
    for (up, down), g in per_seed.groupby(["upstream", "downstream"], sort=False):
        mode = g.peak_lag.mode().iloc[0]
        summary.append({"upstream": up, "downstream": down, "main_stem": (up, down) in MAIN_STEM,
                        "published_days": g.published_days.iloc[0], "peak_lag_by_seed": "/".join(map(str, g.peak_lag)),
                        "modal_peak_lag": int(mode), "seeds_agreeing": int((g.peak_lag == mode).sum()),
                        "stable": int((g.peak_lag == mode).sum()) >= 4,
                        "expected_delay_mean": g.expected_delay.mean(), "expected_delay_min": g.expected_delay.min(),
                        "expected_delay_max": g.expected_delay.max(),
                        "expected_delay_low_flow": g.expected_delay_low.mean(),
                        "expected_delay_high_flow": g.expected_delay_high.mean(),
                        "shorter_at_high_flow_seeds": int((g.expected_delay_high < g.expected_delay_low).sum()),
                        "mean_folds_agreeing": g.folds_agreeing_with_peak.mean(),
                        "peak_weight_mean": g.peak_weight.mean()})
    return per_seed, pd.DataFrame(summary)


def delay_chart(summary, path):
    main = summary[summary.main_stem].reset_index(drop=True)
    labels = [f"{r.upstream.title()}→{r.downstream.title()}" for r in main.itertuples()]
    x = np.arange(len(main))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(x - 0.27, main.published_days, 0.25, color="#9aa5b1", label="Published (Werner & van Dijk 2005)")
    err = [main.expected_delay_mean - main.expected_delay_min, main.expected_delay_max - main.expected_delay_mean]
    ax.bar(x, main.expected_delay_mean, 0.25, yerr=err, capsize=3, color="#2f6f9f",
           label="GNN learned delay (mean of 5 seeds; bars = seed range)")
    ax.scatter(x + 0.27, main.expected_delay_low_flow, marker="v", color="#7aa974", zorder=3, label="GNN, low-flow tercile")
    ax.scatter(x + 0.27, main.expected_delay_high_flow, marker="^", color="#c2553a", zorder=3,
               label="GNN, high-flow tercile")
    for i, r in main.iterrows():
        ax.text(i, -0.45, f"peak {r.modal_peak_lag} d ({r.seeds_agreeing}/5)", ha="center", fontsize=7.5)
    ax.set_xticks(x, labels, fontsize=8)
    ax.set_ylabel("Travel time (days)")
    ax.set_ylim(-0.7, 5.5)
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_title("Learned edge delay per main-stem reach vs published travel time")
    ax.legend(fontsize=7.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def main():
    RESULTS.mkdir(exist_ok=True)
    data = RiverData()
    baselines = pd.read_csv(OUT_DIR / "baselines.csv", parse_dates=["day"])
    frame = load_forecasts(data, "gnn").merge(baselines, on=["day", "node", "lead"], how="left")
    verdicts = []

    # G4 / leaderboard: every node and lead, on days all three models share
    board = frame.dropna(subset=["ridge_up1_cfs", "ridge_up2_cfs"] + seed_columns(frame))
    rows = []
    for (node, lead), g in board.groupby(["node", "lead"]):
        seeds = [pnse(g[c], g.truth_cfs, g.persistence_cfs) for c in seed_columns(g)]
        rows.append({"node": node, "lead": lead, "days": len(g),
                     "ridge_up1_pnse": pnse(g.ridge_up1_cfs, g.truth_cfs, g.persistence_cfs),
                     "ridge_up2_pnse": pnse(g.ridge_up2_cfs, g.truth_cfs, g.persistence_cfs),
                     "gnn_pnse_mean": np.mean(seeds), "gnn_pnse_min": np.min(seeds), "gnn_pnse_max": np.max(seeds),
                     "gnn_ensemble_pnse": pnse(g[seed_columns(g)].mean(axis=1), g.truth_cfs, g.persistence_cfs)})
    leaderboard = pd.DataFrame(rows)
    leaderboard["gnn_minus_ridge_up1"] = leaderboard.gnn_pnse_mean - leaderboard.ridge_up1_pnse
    leaderboard.to_csv(RESULTS / "g4_leaderboard_all_nodes.csv", index=False)
    losses = int((leaderboard.gnn_minus_ridge_up1 < 0).sum())
    verdicts.append({"bar": "G4", "rule": "report every node and lead including losses; Tarbela and Mangla separately",
                     "result": f"{len(leaderboard)} node-leads reported; GNN below ridge+upstream at {losses}",
                     "passed": True})

    # G1
    pairs = compare(frame, "ridge_up1_cfs")
    pairs.to_csv(RESULTS / "g1_gnn_vs_ridge_up1.csv", index=False)
    g1_table, g1_pass = g1(pairs)
    g1_table.to_csv(RESULTS / "g1_medians.csv", index=False)
    l2, l3 = (g1_table.set_index("lead").loc[k] for k in (2, 3))
    verdicts.append({"bar": "G1", "rule": "median pNSE over 19 nodes >= ridge+upstream +0.05 at lead 2 or 3, seed spread > 0",
                     "result": f"lead 2 diff {l2.diff_mean:+.3f} (seeds {l2.diff_min:+.3f} to {l2.diff_max:+.3f}); "
                               f"lead 3 diff {l3.diff_mean:+.3f} (seeds {l3.diff_min:+.3f} to {l3.diff_max:+.3f})",
                     "passed": g1_pass})

    # G2
    rising = frame.truth_cfs > 1.05 * frame.persistence_cfs
    g2_frames = []
    for baseline in ["ridge_up2_cfs", "ridge_up1_cfs"]:
        t = compare(frame, baseline, rows=rising)
        g2_frames.append(t[t.node.isin(["taunsa", "guddu", "sukkur", "kotri"])])
    g2_table = pd.concat(g2_frames)
    g2_table.to_csv(RESULTS / "g2_rising_limb_barrages.csv", index=False)
    lead2 = g2_table[(g2_table.lead == 2) & (g2_table.baseline == "ridge_up2_cfs") & (g2_table.node != "taunsa")]
    wins = lead2[lead2.gnn_pnse_mean >= lead2.baseline_pnse]
    verdicts.append({"bar": "G2", "rule": "rising-day lead-2 GNN pNSE >= ridge+upstream (2-hop) at 2 of Guddu, Sukkur, Kotri",
                     "result": "; ".join(f"{r.node} GNN {r.gnn_pnse_mean:+.2f} vs ridge {r.baseline_pnse:+.2f}"
                                         for r in lead2.itertuples()),
                     "passed": len(wins) >= 2})

    # G3
    per_seed, summary = delay_tables(data, "gnn")
    per_seed.to_csv(RESULTS / "g3_delays_per_seed.csv", index=False)
    summary.to_csv(RESULTS / "g3_delays_summary.csv", index=False)
    main_stem = summary[summary.main_stem]
    stable = int(main_stem.stable.sum())
    verdicts.append({"bar": "G3", "rule": "same peak lag in >= 4 of 5 seeds at >= 4 of 6 main-stem reaches",
                     "result": f"{stable} of 6 stable (" + ", ".join(
                         f"{r.upstream}->{r.downstream} {r.modal_peak_lag} d {r.seeds_agreeing}/5 vs published "
                         f"{r.published_days:g}" for r in main_stem.itertuples()) + ")",
                     "passed": stable >= 4})
    delay_chart(summary, RESULTS / "learned_vs_published_delay.png")

    pd.DataFrame(verdicts).to_csv(RESULTS / "verdicts.csv", index=False)
    for v in verdicts:
        print(f"{v['bar']}: {'PASS' if v['passed'] else 'FAIL'} - {v['result']}")
    print(g1_table.round(3).to_string())
    print(summary.round(2).to_string())

    # GloFAS variant vs ridge + upstream + GloFAS (2015-2023); scored once all 5 seeds x 8 folds exist
    if len(list((OUT_DIR / "gnn_glofas").glob("log_*.csv"))) < 40:
        print("GloFAS variant not finished yet; skipped.")
        return
    gf = load_forecasts(data, "gnn_glofas").merge(baselines, on=["day", "node", "lead"], how="left")
    gf_pairs = compare(gf, "ridge_up1_glofas_cfs")
    gf_pairs.to_csv(RESULTS / "glofas_gnn_vs_ridge_glofas.csv", index=False)
    gf_medians, _ = g1(gf_pairs)
    gf_medians.to_csv(RESULTS / "glofas_medians.csv", index=False)
    _, gf_summary = delay_tables(data, "gnn_glofas")
    gf_summary.to_csv(RESULTS / "glofas_delays_summary.csv", index=False)
    print(gf_medians.round(3).to_string())
    print(gf_summary.round(2).to_string())


if __name__ == "__main__":
    main()
