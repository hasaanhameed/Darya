"""Hidden barrage: hide one gauge and estimate its daily inflow from the gauges just above and below it.

For every FFC node with a gauge upstream and a gauge downstream, the node's own readings are never used as an input.
Three estimates:
  baseline   travel-time-shifted mix: the upstream gauges' outflow a few days earlier, and the downstream gauge's
             inflow a few days later minus the other branches that join there. Lags and the mix are fitted on
             the training seasons.
  ridge      ridge regression on the log flows of the same neighbours, 0-6 days before (upstream) and after (downstream).
  ridge_up   the same with the upstream gauges only. It needs no future readings, so it could run live.

Every estimate is leave-one-season-out: the test season is never seen. The 90% range comes from an inner
leave-one-season-out over the training seasons only.

From apps/backend: python -m scripts.run_experiment_hidden_barrage
"""

import asyncio
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.core.config import settings
from app.forecast.graph_ridge import MIN_COVERAGE_AS_INPUT, build_panel, log_flow, ridge, time_of_year, upstream_inputs
from app.forecast.reference_tables import read_river_edges
from app.twin.usable_values import drop_flagged_values
from scripts.build_forecasts import read_rows

OUT = Path("experiments/reports/hidden_barrage")
DAILY_OUT = settings.gauge_off_dir.parent / "hidden_barrage"  # data/derived/, git-ignored
MAX_LAG = 6  # days; the longest main-stem hop (Taunsa to Guddu) is about 4
RANGE_QUANTILES = (0.05, 0.95)  # a 90% range
MIX_WEIGHTS = np.linspace(0, 1, 11)  # share of the upstream side in the baseline
METHODS = ["baseline", "ridge", "ridge_up"]


# ---------- which gauges are the neighbours ----------

def usable_nodes(panel: pd.DataFrame) -> list[str]:
    return [c.removesuffix("_inflow") for c in panel.columns
            if c.endswith("_inflow") and panel[c].notna().mean() > MIN_COVERAGE_AS_INPUT]


def gauge_below(node: str, edges: pd.DataFrame, panel: pd.DataFrame) -> str | None:
    """The first usable gauge downstream of `node` (passing through one node without data)."""
    for child in edges.loc[edges.upstream_node_id == node, "downstream_node_id"]:
        if child in usable_nodes(panel):
            return child
        for grandchild in edges.loc[edges.upstream_node_id == child, "downstream_node_id"]:
            if grandchild in usable_nodes(panel):
                return grandchild
    return None


def neighbours(node: str, edges: pd.DataFrame, panel: pd.DataFrame) -> dict | None:
    """Flow columns around `node`: what comes in from above, what arrives below, and the other branches joining below."""
    above = upstream_inputs(node, edges, panel)
    below = gauge_below(node, edges, panel)
    if not above or below is None:
        return None
    other_branches = [c for c in upstream_inputs(below, edges, panel)
                      if c not in above and not c.startswith(f"{node}_")]
    return {"above": above, "below": f"{below}_inflow", "other_branches": other_branches}


# ---------- small helpers ----------

def shifted(panel: pd.DataFrame, column: str, days: int) -> pd.Series:
    """`column` moved `days` later (negative: a later reading on this row). Never crosses a season."""
    return panel[column].groupby(panel["season"]).shift(days)


def best_lag(panel: pd.DataFrame, source: str, target: pd.Series, train: pd.Series, sign: int) -> int:
    """The travel time (0..MAX_LAG days) at which `source` best matches `target` on training days."""
    scores = []
    for days in range(MAX_LAG + 1):
        pair = pd.concat([log_flow(shifted(panel, source, sign * days)), log_flow(target)], axis=1)[train].dropna()
        scores.append(pair.corr().iloc[0, 1] if len(pair) > 30 else -1)
    return int(np.argmax(scores))


# ---------- the three estimates; each returns the hidden inflow on every day, fitted on `train` days ----------

def baseline(panel: pd.DataFrame, target: str, around: dict, train: pd.Series) -> pd.Series:
    truth = panel[target]
    from_above = sum(shifted(panel, c, best_lag(panel, c, truth, train, +1)) for c in around["above"])
    below_lag = best_lag(panel, around["below"], truth, train, -1)
    from_below = shifted(panel, around["below"], -below_lag)
    for branch in around["other_branches"]:
        branch_lag = best_lag(panel, branch, panel[around["below"]], train, +1)  # branch to the gauge below
        from_below = from_below - shifted(panel, branch, branch_lag - below_lag)
    from_below = from_below.clip(lower=0)

    def mix(weight: float) -> pd.Series:
        return weight * from_above + (1 - weight) * from_below

    errors = [((log_flow(mix(w)) - log_flow(truth))[train] ** 2).mean() for w in MIX_WEIGHTS]
    return mix(MIX_WEIGHTS[int(np.nanargmin(errors))])


def ridge_inputs(panel: pd.DataFrame, around: dict, use_below: bool) -> pd.DataFrame:
    parts = {f"{c}_minus{d}": log_flow(shifted(panel, c, d)) for c in around["above"] for d in range(MAX_LAG + 1)}
    if use_below:
        for c in [around["below"], *around["other_branches"]]:
            parts |= {f"{c}_plus{d}": log_flow(shifted(panel, c, -d)) for d in range(MAX_LAG + 1)}
    return pd.concat([pd.DataFrame(parts), time_of_year(panel)], axis=1)


def ridge_estimate(inputs: pd.DataFrame, truth: pd.Series, train: pd.Series) -> pd.Series:
    known = inputs.notna().all(axis=1)
    fit_rows = train & known & truth.notna()
    model = ridge().fit(inputs[fit_rows], log_flow(truth[fit_rows]))
    return pd.Series(np.expm1(model.predict(inputs[known])), index=inputs.index[known]).reindex(inputs.index)


def estimator(method: str, panel: pd.DataFrame, target: str, around: dict):
    """A function: training-season mask -> estimate on every day."""
    if method == "baseline":
        return lambda train: baseline(panel, target, around, train)
    inputs = ridge_inputs(panel, around, use_below=(method == "ridge"))
    return lambda train: ridge_estimate(inputs, panel[target], train)


# ---------- leave-one-season-out with a 90% range ----------

def held_out(panel: pd.DataFrame, target: str, estimate) -> pd.DataFrame:
    """Each season estimated without itself; its range from the other seasons' held-out errors."""
    truth = panel[target]
    seasons = sorted(panel["season"].unique())
    frames = []
    for season in seasons:
        rows = panel["season"] == season
        flow = estimate(panel["season"] != season)[rows]
        inner_errors = []
        for other in seasons:
            if other == season:
                continue
            other_rows = panel["season"] == other
            inner = estimate(~panel["season"].isin([season, other]))[other_rows]
            inner_errors.append((log_flow(truth[other_rows]) - log_flow(inner)).dropna())
        low, high = pd.concat(inner_errors).quantile(list(RANGE_QUANTILES))
        frames.append(pd.DataFrame({"flow_cfs": flow, "low_cfs": np.expm1(log_flow(flow) + low),
                                    "high_cfs": np.expm1(log_flow(flow) + high), "truth_cfs": truth[rows],
                                    "season": season}))
    return pd.concat(frames)


# ---------- scores ----------

def peak_errors_pct(scored: pd.DataFrame) -> pd.Series:
    """Per season: (estimated season peak - real season peak) / real season peak, in %."""
    peaks = scored.groupby("season")[["flow_cfs", "truth_cfs"]].max()
    return 100 * (peaks.flow_cfs / peaks.truth_cfs - 1)


def scores(estimates: pd.DataFrame) -> dict:
    scored = estimates.dropna(subset=["flow_cfs", "truth_cfs"])
    scored = scored[scored.truth_cfs > 0]
    flow, truth = scored.flow_cfs, scored.truth_cfs
    ape = 100 * (flow - truth).abs() / truth
    high = truth >= truth.quantile(0.9)
    low = truth <= truth.quantile(0.5)
    peaks = peak_errors_pct(scored)
    inside = (truth >= scored.low_cfs) & (truth <= scored.high_cfs)
    return {
        "days": len(scored),
        "share_of_days_estimated": len(scored) / estimates.truth_cfs.notna().sum(),
        "nse": 1 - ((flow - truth) ** 2).sum() / ((truth - truth.mean()) ** 2).sum(),
        "bias_pct": 100 * (flow.sum() / truth.sum() - 1),
        "mape_pct": ape.mean(),
        "high_flow_mape_pct": ape[high].mean(),
        "high_flow_bias_pct": 100 * (flow[high].sum() / truth[high].sum() - 1),
        "low_flow_mape_pct": ape[low].mean(),
        "low_flow_bias_pct": 100 * (flow[low].sum() / truth[low].sum() - 1),
        "peak_error_median_pct": peaks.median(),
        "peak_error_worst_pct": peaks.loc[peaks.abs().idxmax()],
        "peak_error_2022_pct": peaks.get(2022, np.nan),
        "range_coverage_pct": 100 * inside.mean(),
        "range_width_pct": 100 * ((scored.high_cfs - scored.low_cfs) / flow).median(),
    }


# ---------- run ----------

def plot(daily: pd.DataFrame, nodes: list[str], season: int, path: Path) -> None:
    fig, axes = plt.subplots(len(nodes), 1, figsize=(10, 2.6 * len(nodes)), sharex=True)
    for ax, node in zip(axes, nodes):
        rows = daily[(daily.node_id == node) & (daily.method == "ridge") & (daily.season == season)]
        ax.fill_between(rows.day, rows.low_cfs / 1000, rows.high_cfs / 1000, alpha=0.3, label="90% range")
        ax.plot(rows.day, rows.flow_cfs / 1000, label="estimate (gauge hidden)")
        ax.plot(rows.day, rows.truth_cfs / 1000, "k", lw=1, label="real reading")
        ax.set_title(f"{node.title()} {season}: estimated from its neighbours only")
        ax.set_ylabel("inflow (1000 cfs)")
    axes[0].legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=120)


def main() -> None:
    panel = build_panel(drop_flagged_values(asyncio.run(read_rows()), ["inflow_cfs", "outflow_cfs"]))
    edges = read_river_edges()
    nodes = [n for n in sorted(c.removesuffix("_inflow") for c in panel.columns if c.endswith("_inflow"))
             if neighbours(n, edges, panel)]
    daily, table = [], []
    for node in nodes:
        around = neighbours(node, edges, panel)
        print(f"{node}: above {around['above']}, below {around['below']}, other branches {around['other_branches']}")
        for method in METHODS:
            estimates = held_out(panel, f"{node}_inflow", estimator(method, panel, f"{node}_inflow", around))
            daily.append(estimates.rename_axis("day").reset_index().assign(node_id=node, method=method))
            table.append({"node_id": node, "method": method, "above": " + ".join(around["above"]),
                          "below": around["below"], "other_branches": " + ".join(around["other_branches"]),
                          **scores(estimates)})
    daily, table = pd.concat(daily), pd.DataFrame(table)

    OUT.mkdir(parents=True, exist_ok=True)
    DAILY_OUT.mkdir(parents=True, exist_ok=True)
    table.round(3).to_csv(OUT / "scores.csv", index=False)
    daily.to_csv(DAILY_OUT / "daily_estimates.csv", index=False)
    plot(daily, ["taunsa", "guddu", "sukkur"], 2022, OUT / "main_indus_2022.png")
    columns = ["node_id", "method", "nse", "bias_pct", "mape_pct", "high_flow_mape_pct", "low_flow_mape_pct",
               "peak_error_median_pct", "peak_error_2022_pct", "range_coverage_pct", "range_width_pct"]
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(table[columns].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
