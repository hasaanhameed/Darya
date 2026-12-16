"""Graph ridge: forecast a node's flow from its own recent flow and its upstream gauges (ADR-053).

This is the model from the FFC flood-season benchmark (experiments/ffc_benchmark on exp/ffc-benchmark, bet 1):
log flow over the last 7 days at the node and at each measured node one step upstream, plus the time of year,
into a ridge regression that predicts the log flow `lead` days ahead.

Timing (ADR-031): a forecast is issued on the morning of day t. FFC values for day d are known on the morning
of d+1, so the newest input is day t-1. Lead 1 is day t, lead 2 is t+1, lead 3 is t+2.

Every forecast is out of sample: the season it is made for is left out of training (leave-one-season-out).
The 80% range and the choice between the model and persistence come from a second, inner leave-one-season-out
over the remaining seasons only, so nothing from the forecast's own season is used.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

LEADS = [1, 2, 3]
LAGS = 7
RIDGE_ALPHAS = np.logspace(-2, 4, 13)
RANGE_QUANTILES = (0.10, 0.90)  # an 80% range
MIN_COVERAGE_AS_INPUT = 0.8  # an upstream gauge is used as an input only if it has a value on 80% of days

MODEL_NAME = "graph_ridge"
PERSISTENCE_NAME = "persistence"


def build_panel(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per flood-season day (1 Jul to 31 Oct of every season in `rows`), one column per node and field.

    `rows` has node_id, observed_on, inflow_cfs and outflow_cfs. Columns come out as '<node>_inflow', '<node>_outflow'.
    """
    rows = rows.assign(observed_on=pd.to_datetime(rows["observed_on"]))
    wide = rows.pivot_table(index="observed_on", columns="node_id", values=["inflow_cfs", "outflow_cfs"],
                            aggfunc="first")
    wide.columns = [f"{node}_{field.removesuffix('_cfs')}" for field, node in wide.columns]
    seasons = sorted(rows["observed_on"].dt.year.unique())
    days = pd.DatetimeIndex([d for season in seasons for d in pd.date_range(f"{season}-07-01", f"{season}-10-31")])
    panel = wide.reindex(days)
    panel.index.name = "day"
    panel["season"] = panel.index.year
    return panel


def measured_nodes(panel: pd.DataFrame) -> list[str]:
    return sorted(c.removesuffix("_inflow") for c in panel.columns if c.endswith("_inflow"))


def upstream_inputs(node: str, edges: pd.DataFrame, panel: pd.DataFrame) -> list[str]:
    """The flow columns of the measured nodes one step upstream of `node`.

    A node without FFC data (Ghazi Barotha, Warsak) is passed through to the node above it.
    For each upstream node the flow it passes on is used: its outflow when FFC gives one, else its inflow.
    """
    usable = [n for n in measured_nodes(panel) if panel[f"{n}_inflow"].notna().mean() > MIN_COVERAGE_AS_INPUT]
    found = []
    for parent in edges.loc[edges.downstream_node_id == node, "upstream_node_id"]:
        if parent in usable:
            found.append(parent)
        else:
            grandparents = edges.loc[edges.downstream_node_id == parent, "upstream_node_id"]
            found += [g for g in grandparents if g in usable]
    columns = []
    for upstream in dict.fromkeys(found):
        outflow = f"{upstream}_outflow"
        has_outflow = outflow in panel and panel[outflow].notna().mean() > 0.5
        columns.append(outflow if has_outflow else f"{upstream}_inflow")
    return columns


def log_flow(values: pd.Series) -> pd.Series:
    return np.log1p(values.clip(lower=0))


def lagged(panel: pd.DataFrame, column: str, lead: int) -> pd.DataFrame:
    """Log of `column` on the LAGS days before the issue day, labelled by target day. Shifts stay inside a season."""
    values = log_flow(panel[column]).groupby(panel["season"])
    return pd.DataFrame({f"{column}_lag{j}": values.shift(lead + j - 1) for j in range(1, LAGS + 1)})


def time_of_year(panel: pd.DataFrame) -> pd.DataFrame:
    day = panel.index.dayofyear
    return pd.DataFrame({"season_sin": np.sin(2 * np.pi * day / 365.25),
                         "season_cos": np.cos(2 * np.pi * day / 365.25)}, index=panel.index)


@dataclass
class Design:
    """Model inputs and answers for one node and lead, one row per target day that has every value."""

    X: pd.DataFrame
    truth_cfs: pd.Series
    persistence_cfs: pd.Series  # the last known value: the target column `lead` days before the target day
    season: pd.Series


def build_design(panel: pd.DataFrame, node: str, lead: int, upstream_columns: list[str]) -> Design:
    target = f"{node}_inflow"
    parts = [lagged(panel, column, lead) for column in [target, *upstream_columns]]
    X = pd.concat([*parts, time_of_year(panel)], axis=1)
    persistence = panel[target].groupby(panel["season"]).shift(lead).rename("persistence")
    frame = pd.concat([X, panel[target].rename("truth"), persistence, panel["season"]], axis=1).dropna()
    return Design(frame[X.columns], frame["truth"], frame["persistence"], frame["season"])


def ridge():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=RIDGE_ALPHAS))


def held_out_predictions(design: Design, seasons: list[int]) -> pd.Series:
    """Ridge predictions (cfs) for the days of `seasons`, each season predicted by a model trained without it.

    Only the rows of `seasons` are used for training as well, so a season outside the list never leaks in.
    """
    inside = design.season.isin(seasons)
    prediction = pd.Series(np.nan, index=design.X.index)
    for test in seasons:
        test_rows, train_rows = design.season == test, inside & (design.season != test)
        if test_rows.sum() == 0 or train_rows.sum() < 50:
            continue
        model = ridge().fit(design.X[train_rows], log_flow(design.truth_cfs[train_rows]))
        prediction[test_rows] = np.expm1(model.predict(design.X[test_rows]))
    return prediction


def pnse(prediction: pd.Series, truth: pd.Series, persistence: pd.Series) -> float:
    """1 - SSE(prediction) / SSE(persistence), over the days that have a prediction. 0 = as good as persistence."""
    ok = prediction.notna()
    baseline = ((persistence[ok] - truth[ok]) ** 2).sum()
    return float(1 - ((prediction[ok] - truth[ok]) ** 2).sum() / baseline) if baseline > 0 else float("nan")


def range_factors(prediction: pd.Series, truth: pd.Series) -> tuple[float, float]:
    """The 10th and 90th percentiles of truth / prediction, from held-out days."""
    ok = prediction.notna() & (prediction > 0)
    ratio = truth[ok] / prediction[ok]
    return float(ratio.quantile(RANGE_QUANTILES[0])), float(ratio.quantile(RANGE_QUANTILES[1]))


def forecast_node_lead(panel: pd.DataFrame, node: str, lead: int, upstream_columns: list[str]) -> pd.DataFrame:
    """Out-of-sample forecasts for every target day of every season, for one node and lead.

    For each season s:
    - the ridge model is trained on all other seasons;
    - an inner leave-one-season-out over those other seasons gives held-out errors, which set the 80% range
      and decide whether the ridge beat persistence there. If it did not, persistence is served instead.
    """
    design = build_design(panel, node, lead, upstream_columns)
    all_seasons = sorted(design.season.unique())
    outer = held_out_predictions(design, all_seasons)
    frames = []
    for season in all_seasons:
        others = [s for s in all_seasons if s != season]
        inner = held_out_predictions(design, others)
        in_others = design.season.isin(others)
        ridge_skill = pnse(inner[in_others], design.truth_cfs[in_others], design.persistence_cfs[in_others])
        use_ridge = bool(ridge_skill > 0)
        rows = design.season == season
        if use_ridge:
            flow = outer[rows]
            low_factor, high_factor = range_factors(inner[in_others], design.truth_cfs[in_others])
        else:
            flow = design.persistence_cfs[rows]
            low_factor, high_factor = range_factors(design.persistence_cfs[in_others], design.truth_cfs[in_others])
        frames.append(pd.DataFrame({
            "target_on": flow.index.date,
            "flow_cfs": flow.values,
            "low_cfs": flow.values * low_factor,
            "high_cfs": flow.values * high_factor,
            "model": MODEL_NAME if use_ridge else PERSISTENCE_NAME,
            "truth_cfs": design.truth_cfs[rows].values,
            "persistence_cfs": design.persistence_cfs[rows].values,
            "ridge_cfs": outer[rows].values,
            "season": season,
        }))
    result = pd.concat(frames, ignore_index=True).dropna(subset=["flow_cfs"])
    result["node_id"] = node
    result["lead_days"] = lead
    result["issued_on"] = pd.to_datetime(result["target_on"]) - pd.to_timedelta(lead - 1, unit="D")
    result["issued_on"] = result["issued_on"].dt.date
    return result


def forecast_all(panel: pd.DataFrame, edges: pd.DataFrame) -> pd.DataFrame:
    """Out-of-sample forecasts for every measured node, lead and season."""
    frames = []
    for node in measured_nodes(panel):
        upstream_columns = upstream_inputs(node, edges, panel)
        for lead in LEADS:
            frames.append(forecast_node_lead(panel, node, lead, upstream_columns))
    return pd.concat(frames, ignore_index=True)


def skill_table(forecasts: pd.DataFrame, low_cfs_by_node: pd.Series) -> pd.DataFrame:
    """Measured skill per node and lead over every season, as served and for the ridge alone.

    - served_pnse: the forecasts the dashboard shows (ridge or persistence per season), against persistence.
    - ridge_pnse: the ridge in every season, the same figure as the benchmark's leaderboard.
    - range coverage: share of days whose outcome fell inside the 80% range, on all days and on flood days
      (outcome at or above the site's Low limit).
    """
    rows = []
    for (node, lead), group in forecasts.groupby(["node_id", "lead_days"]):
        inside = (group.truth_cfs >= group.low_cfs) & (group.truth_cfs <= group.high_cfs)
        low_limit = low_cfs_by_node.get(node)
        flood = group.truth_cfs >= low_limit if low_limit is not None and not np.isnan(low_limit) else None
        rows.append({
            "node_id": node,
            "lead_days": lead,
            "served_pnse": pnse(group.flow_cfs, group.truth_cfs, group.persistence_cfs),
            "ridge_pnse": pnse(group.ridge_cfs, group.truth_cfs, group.persistence_cfs),
            "seasons_with_ridge": int(group.loc[group.model == MODEL_NAME, "season"].nunique()),
            "seasons": int(group.season.nunique()),
            "days": len(group),
            "range_coverage": float(inside.mean()),
            "flood_days": int(flood.sum()) if flood is not None else 0,
            "flood_range_coverage": float(inside[flood].mean()) if flood is not None and flood.any() else None,
        })
    return pd.DataFrame(rows)
