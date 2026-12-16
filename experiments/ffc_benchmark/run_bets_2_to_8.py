"""Bets 2-8 of PLAN.md. Needs the forecasts written by run_bet1_leaderboard.py.

Writes one CSV per bet to results/ and results/verdicts.csv (each bet against its pre-registered bar).
Run: python experiments/ffc_benchmark/run_bets_2_to_8.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from benchmark_data import (CACHE_DIR, load_edges, load_ffc_panel, load_glofas_cfs, load_sentinel1,
                            load_thresholds, log_flow, release_column, upstream_nodes)
from benchmark_models import block_bootstrap_difference, build_design, loso_predict, pnse, ridge

RESULTS = Path(__file__).parent / "results"
verdicts = []


def verdict(bet, bar, result, passed):
    verdicts.append({"bet": bet, "bar": bar, "result": result, "passed": passed})
    print(f"BET {bet}: {'PASS' if passed else 'FAIL'} - {result}", flush=True)


def skill_vs_persistence(pred, truth, pers, rows):
    """pNSE on a subset of days, with its 95% block-bootstrap interval."""
    point, lo, hi = block_bootstrap_difference(pred[rows], pers[rows], truth[rows], pers[rows])
    return point, lo, hi, int(rows.sum())


# ---------- Bet 2: downstream barrages on rising limbs and peaks ----------
def bet2(panel, edges):
    available = [n for n in ["tarbela", "jinnah", "chashma", "taunsa", "guddu", "sukkur", "kotri",
                             "trimmu", "panjnad", "mangla", "rasul", "qadirabad", "marala", "khanki"]
                 if panel[f"{n}_inflow"].notna().mean() > 0.8]
    rows_out = []
    for node in ["taunsa", "guddu", "sukkur", "kotri"]:
        ups = upstream_nodes(node, edges, available, hops=2)
        up_cols = [release_column(panel, u) for u in ups]
        target = f"{node}_inflow"
        for lead in [1, 2, 3, 5]:
            X, y, pers, truth, season = build_design(panel, target, lead, [target], up_cols,
                                                     own_lags=10, upstream_lags=10)
            pred = loso_predict(X, y, season, ridge)
            rising = truth > 1.05 * pers
            peak = truth >= truth.quantile(0.9)
            for name, subset in [("all", truth.notna()), ("rising_limb", rising), ("peak", peak)]:
                p, lo, hi, n = skill_vs_persistence(pred, truth, pers, subset)
                rows_out.append({"node": node, "upstream": "+".join(ups), "lead": lead, "days": name,
                                 "n_days": n, "pnse": p, "ci_low": lo, "ci_high": hi})
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet2_downstream_barrages.csv", index=False)
    lead2 = table[(table.lead == 2) & (table.days == "rising_limb")]
    wins = lead2[(lead2.pnse >= 0.20) & (lead2.ci_low > 0)]
    verdict(2, "rising-limb pNSE >= +0.20 at lead 2 with CI > 0 at 3 of 4 barrages",
            f"{len(wins)} of 4 pass ({', '.join(f'{r.node} {r.pnse:+.2f}' for r in lead2.itertuples())})",
            len(wins) >= 3)


# ---------- Bet 3: travel times ----------
REACHES = [("tarbela", "jinnah", 3.0), ("jinnah", "chashma", 0.5), ("chashma", "taunsa", 2.5),
           ("taunsa", "guddu", 4.0), ("guddu", "sukkur", 1.0), ("sukkur", "kotri", 3.0)]


def bet3(panel):
    rows_out = []
    for up, down, published in REACHES:
        up_change = log_flow(panel[release_column(panel, up)]).groupby(panel.season).diff()
        down_change = log_flow(panel[f"{down}_inflow"]).groupby(panel.season).diff()
        correlations = {}
        for lag in range(0, 9):
            shifted = up_change.groupby(panel.season).shift(lag)
            correlations[lag] = down_change.corr(shifted)
        best = max(correlations, key=correlations.get)
        rows_out.append({"upstream": up, "downstream": down, "published_days": published, "best_lag_days": best,
                         "best_correlation": correlations[best], "within_1_day": abs(best - published) <= 1,
                         **{f"corr_lag{k}": v for k, v in correlations.items()}})
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet3_travel_times.csv", index=False)
    hits = int(table.within_1_day.sum())
    verdict(3, "best-matching lag within 1 day of published at 4 of 6 reaches",
            f"{hits} of 6 within 1 day (" + ", ".join(f"{r.upstream}->{r.downstream} {r.best_lag_days} vs {r.published_days}"
                                                     for r in table.itertuples()) + ")", hits >= 4)


# ---------- Bet 4: flood onset warnings ----------
def bet4(forecasts, thresholds):
    f = forecasts[forecasts.lead == 2].copy()
    f["low_cfs"] = f.node.map(thresholds)
    f = f.dropna(subset=["low_cfs"]).sort_values(["node", "day"])
    rows_out = []
    for (node, season), g in f.groupby(["node", "season"]):
        g = g.set_index("day")
        above = g.truth_cfs >= g.low_cfs
        prev_above = above.shift(1, fill_value=False)
        onset = above & ~prev_above
        new_warning = (g.ridge_graph_cfs >= g.low_cfs) & (g.persistence_cfs < g.low_cfs)
        near = above | above.shift(1, fill_value=False) | above.shift(-1, fill_value=False)
        rows_out.append({"node": node, "season": season, "onsets": int(onset.sum()),
                         "onsets_warned": int((onset & (g.ridge_graph_cfs >= g.low_cfs)).sum()),
                         "warnings": int(new_warning.sum()), "false_warnings": int((new_warning & ~near).sum())})
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet4_flood_onset.csv", index=False)
    total = table.sum(numeric_only=True)
    hit_rate = total.onsets_warned / total.onsets
    far = total.false_warnings / total.warnings if total.warnings else np.nan
    verdict(4, "pooled hit rate >= 50% and false-alarm ratio <= 50% at lead 2",
            f"{int(total.onsets_warned)} of {int(total.onsets)} onsets warned (hit rate {hit_rate:.0%}); "
            f"{int(total.false_warnings)} of {int(total.warnings)} warnings false (FAR {far:.0%})",
            hit_rate >= 0.5 and far <= 0.5)


# ---------- Bet 5: GloFAS as an extra input ----------
def bet5(panel, edges):
    glofas = load_glofas_cfs(panel)
    in2015 = panel[panel.season >= 2015]
    seasons = [s for s in sorted(in2015.season.unique())]
    available = [n for n in glofas.columns if f"{n}_inflow" in panel and panel[f"{n}_inflow"].notna().mean() > 0.8]
    rows_out = []
    lead = 3
    for node in available:
        target = f"{node}_inflow"
        ups = upstream_nodes(node, edges, available, hops=1)
        up_cols = [release_column(panel, u) for u in ups]
        sub = in2015.copy()
        sub["glofas"] = glofas.loc[sub.index, node]
        realistic = pd.DataFrame({f"glofas_lag{j}": log_flow(sub.glofas).groupby(sub.season).shift(lead + j - 1)
                                  for j in (1, 2, 3)}, index=sub.index)
        oracle = pd.DataFrame({"glofas_target_day": log_flow(sub.glofas)}, index=sub.index)
        designs = {name: build_design(sub, target, lead, [target], up_cols, extra=extra)
                   for name, extra in [("base", None), ("realistic", realistic), ("oracle", oracle)]}
        common = designs["base"][0].index
        for d in designs.values():
            common = common.intersection(d[0].index)
        preds = {}
        for name, (X, y, pers, truth, season) in designs.items():
            preds[name] = loso_predict(X.loc[common], y.loc[common], season.loc[common], ridge, seasons=seasons)
        _, _, pers, truth, _ = designs["base"]
        pers, truth = pers.loc[common], truth.loc[common]
        row = {"node": node, **{f"pnse_{k}": pnse(v, truth, pers) for k, v in preds.items()}}
        for name in ("realistic", "oracle"):
            d, lo, hi = block_bootstrap_difference(preds[name], preds["base"], truth, pers)
            row.update({f"{name}_minus_base": d, f"{name}_ci_low": lo, f"{name}_ci_high": hi})
        rows_out.append(row)
        print("bet5", node, {k: round(v, 3) for k, v in row.items() if k.startswith("pnse")}, flush=True)
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet5_glofas_input.csv", index=False)
    wins = int((table.realistic_ci_low > 0).sum())
    oracle_wins = int((table.oracle_ci_low > 0).sum())
    verdict(5, "realistic GloFAS (to t-1) clearly improves lead-3 ridge at >= half of nodes",
            f"realistic clearly better at {wins} of {len(table)} nodes; oracle (target-day GloFAS) at {oracle_wins}",
            wins >= len(table) / 2)


# ---------- Bet 6: Sentinel-1 water area as a gauge ----------
def bet6(panel, thresholds):
    s1 = load_sentinel1()
    rows_out = []
    for reach, g in s1.groupby("reach_id"):
        node = g.downstream_node_id.iloc[0]
        col = f"{node}_inflow"
        if col not in panel or node not in thresholds:
            continue
        g = g[g.day.isin(panel.index)].copy()
        g["flow_cfs"] = panel.loc[g.day, col].to_numpy()
        g = g.dropna(subset=["flow_cfs", "water_area_km2"])
        g["flooding"] = g.flow_cfs >= thresholds[node]
        g["area_per_covered"] = g.water_area_km2 / g.covered_fraction.clip(lower=0.05)
        both = g.flooding.nunique() == 2
        rows_out.append({"reach": reach, "node": node, "passes": len(g), "flood_passes": int(g.flooding.sum()),
                         "auc_raw_area": roc_auc_score(g.flooding, g.water_area_km2) if both else np.nan,
                         "auc_area_per_covered": roc_auc_score(g.flooding, g.area_per_covered) if both else np.nan})
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet6_sentinel1_auc.csv", index=False)
    scored = table.dropna(subset=["auc_raw_area"])
    wins = int((scored.auc_raw_area >= 0.75).sum())
    verdict(6, "AUC >= 0.75 at >= half of reaches with both flood and non-flood passes (2022-2023)",
            f"{wins} of {len(scored)} reaches reach AUC 0.75 (median AUC {scored.auc_raw_area.median():.2f})",
            len(scored) > 0 and wins >= len(scored) / 2)


# ---------- Bet 7: dam releases ----------
def bet7(panel):
    rows_out = []
    for dam in ["tarbela", "mangla", "chashma"]:
        target = f"{dam}_outflow"
        own = [target, f"{dam}_inflow"] + ([f"{dam}_level"] if panel[f"{dam}_level"].notna().mean() > 0.5 else [])
        for lead in [1, 2, 3]:
            X, y, pers, truth, season = build_design(panel, target, lead, own, [])
            pred = loso_predict(X, y, season, ridge)
            p, lo, hi = block_bootstrap_difference(pred, pers, truth, pers)
            rows_out.append({"dam": dam, "lead": lead, "inputs": "+".join(own), "pnse": p, "ci_low": lo, "ci_high": hi,
                             "days": int(pred.notna().sum())})
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet7_dam_releases.csv", index=False)
    lead1 = table[table.lead == 1]
    wins = lead1[(lead1.pnse >= 0.10) & (lead1.ci_low > 0)]
    verdict(7, "lead-1 release pNSE >= +0.10 with CI > 0 at 2 of 3 dams",
            f"{len(wins)} of 3 pass ({', '.join(f'{r.dam} {r.pnse:+.2f}' for r in lead1.itertuples())})", len(wins) >= 2)


# ---------- Bet 8: calibrated intervals ----------
def interval_coverage(f, thresholds, lead, method, target=0.80, gamma=0.02):
    """80% intervals from log residuals of the other seasons. Returns one row per test day."""
    f = f.copy()
    f["low_cfs"] = f.node.map(thresholds)
    f["resid"] = log_flow(f.truth_cfs) - log_flow(f.ridge_graph_cfs)
    f["regime_flood"] = f.persistence_cfs >= f.low_cfs
    out = []
    for (node, season), test in f.groupby(["node", "season"]):
        calib = f[(f.node == node) & (f.season != season)]
        test = test.sort_values("day")
        alpha = 1 - target
        hits = []
        for i, row in enumerate(test.itertuples()):
            pool = calib
            if method == "flow_dependent":
                same = calib[calib.regime_flood == row.regime_flood]
                pool = same if len(same) >= 30 else calib
            a = alpha
            if method == "adaptive":
                known = hits[:max(0, i - lead + 1)]  # outcomes of days whose truth is already known
                a = alpha
                for h in known:
                    a = a + gamma * ((1 - target) - (0 if h else 1))
                a = float(np.clip(a, 0.01, 0.6))
            lo_q, hi_q = pool.resid.quantile([a / 2, 1 - a / 2])
            centre = np.log1p(row.ridge_graph_cfs)
            lower, upper = np.expm1(centre + lo_q), np.expm1(centre + hi_q)
            hit = lower <= row.truth_cfs <= upper
            hits.append(hit)
            out.append({"node": node, "season": season, "day": row.day, "flood_day": row.truth_cfs >= row.low_cfs,
                        "covered": hit, "width_cfs": upper - lower})
    return pd.DataFrame(out)


def bet8(forecasts, thresholds):
    rows_out = []
    for lead in [1, 2]:
        f = forecasts[(forecasts.lead == lead) & forecasts.node.isin(thresholds.index)].dropna(subset=["ridge_graph_cfs"])
        plain_width = None
        for method in ["plain", "flow_dependent", "adaptive"]:
            days = interval_coverage(f, thresholds, lead, method)
            flood = days[days.flood_day]
            width = flood.width_cfs.mean()
            if method == "plain":
                plain_width = width
            rows_out.append({"lead": lead, "method": method, "coverage_all_days": days.covered.mean(),
                             "coverage_flood_days": flood.covered.mean(), "flood_days": len(flood),
                             "mean_width_flood_cfs": width, "width_vs_plain": width / plain_width})
            print("bet8", rows_out[-1], flush=True)
    table = pd.DataFrame(rows_out)
    table.to_csv(RESULTS / "bet8_intervals.csv", index=False)
    good = table[(table.coverage_flood_days.between(0.75, 0.85)) & (table.width_vs_plain <= 1.5)]
    passing = [m for m in ["flow_dependent", "adaptive"] if set(good[good.method == m].lead) == {1, 2}]
    verdict(8, "a method gives 75-85% flood-day coverage at leads 1 and 2 with width <= 1.5x plain",
            "; ".join(f"lead {r.lead} {r.method}: {r.coverage_flood_days:.0%} ({r.width_vs_plain:.2f}x)"
                      for r in table.itertuples()), bool(passing))


def main():
    panel, edges, thresholds = load_ffc_panel(), load_edges(), load_thresholds()
    forecasts = pd.read_csv(CACHE_DIR / "forecasts_bet1.csv", parse_dates=["day"])
    leaderboard = pd.read_csv(RESULTS / "bet1_graph_vs_own.csv")
    lead2 = leaderboard[leaderboard.lead == 2]
    verdict(1, "graph ridge clearly better than own-lag ridge at lead 2 in >= half of nodes with an upstream node",
            f"{int(lead2.clearly_better.sum())} of {len(lead2)} nodes", lead2.clearly_better.sum() >= len(lead2) / 2)
    for step in (lambda: bet2(panel, edges), lambda: bet3(panel), lambda: bet4(forecasts, thresholds),
                 lambda: bet6(panel, thresholds), lambda: bet7(panel), lambda: bet8(forecasts, thresholds),
                 lambda: bet5(panel, edges)):
        step()
        pd.DataFrame(verdicts).to_csv(RESULTS / "verdicts.csv", index=False)


if __name__ == "__main__":
    main()
