"""What happens when one gauge stops reporting: estimate its flow, then forecast again (ADR-056).

1. Hide every reading of the gauge.
2. Estimate its flow each day from all the other gauges: their inflow that day and the 3 days before, the water
   released by the gauges directly upstream over the last 10 days, and the time of year, in a ridge regression.
3. Run the dashboard's own forecast model (graph_ridge) with the estimate in place of the real readings. The model
   is the same one, trained with the gauge on.
4. Also run it with the gauge's training average instead, to show what happens without an estimate.

Only forecasts that read the gauge change: the gauge's own, and those of the stations directly below it.

Every number is out of sample. The season being forecast is left out of both the estimate and the forecast model,
and the 80% ranges come from an inner leave-one-season-out over the other seasons, as in graph_ridge.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.forecast.graph_ridge import (
    LEADS,
    MIN_COVERAGE_AS_INPUT,
    MODEL_NAME,
    Design,
    build_design,
    forecast_node_lead,
    lagged,
    log_flow,
    measured_nodes,
    range_factors,
    ridge,
    time_of_year,
    upstream_inputs,
)

# Every gauge with FFC daily flows, by river and upstream first: the order of the dashboard's list (ADR-058).
SIMULATED_GAUGES = [
    "tarbela", "jinnah", "chashma", "taunsa", "guddu", "sukkur", "kotri",  # Indus
    "nowshera",  # Kabul
    "mangla", "rasul",  # Jhelum
    "marala", "khanki", "qadirabad", "trimmu", "panjnad",  # Chenab
    "balloki", "sidhnai",  # Ravi
    "sulemanki", "islam",  # Sutlej
]
ESTIMATE_DAYS = 4  # the day itself and the 3 days before
RELEASE_DAYS = 11  # the day itself and the 10 days before: water can take over a week to reach Kotri


def input_gauges(panel: pd.DataFrame, gauge: str) -> list[str]:
    """The other gauges the estimate reads."""
    return [n for n in measured_nodes(panel)
            if n != gauge and panel[f"{n}_inflow"].notna().mean() > MIN_COVERAGE_AS_INPUT]


def stations_reading(gauge: str, panel: pd.DataFrame, edges: pd.DataFrame) -> list[str]:
    """The stations whose forecast uses `gauge`: itself, then the ones directly below it."""
    below = [n for n in measured_nodes(panel)
             if any(c in gauge_columns(gauge) for c in upstream_inputs(n, edges, panel))]
    return [gauge, *below]


def gauge_columns(gauge: str) -> list[str]:
    return [f"{gauge}_inflow", f"{gauge}_outflow"]


def recent_flow(panel: pd.DataFrame, column: str, days: int) -> pd.DataFrame:
    """Log of `column` on each day and the days before it, `days` in all. Shifts stay inside a season."""
    by_season = log_flow(panel[column]).groupby(panel["season"])
    return pd.concat([by_season.shift(day).rename(f"{column}_{day}") for day in range(days)], axis=1)


class GaugeEstimator:
    """Estimates one gauge's flow from the others, remembering each result because the nested loops repeat them."""

    def __init__(self, panel: pd.DataFrame, gauge: str, edges: pd.DataFrame):
        self.panel = panel
        flows = [recent_flow(panel, f"{n}_inflow", ESTIMATE_DAYS) for n in input_gauges(panel, gauge)]
        # What a dam or barrage lets through can be far from what reaches it, so its outflow is read as well.
        releases = [recent_flow(panel, column, RELEASE_DAYS) for column in upstream_inputs(gauge, edges, panel)
                    if column.endswith("_outflow")]
        self.inputs = pd.concat([*flows, *releases, time_of_year(panel)], axis=1)
        self.results: dict[tuple, pd.Series] = {}

    def estimate(self, column: str, season: int, left_out: frozenset[int]) -> pd.Series:
        """`column` (inflow or outflow) on every day of `season`, from a model trained without the `left_out` seasons."""
        key = (column, season, left_out)
        if key not in self.results:
            truth = log_flow(self.panel[column])
            train = ~self.panel["season"].isin(left_out) & truth.notna()
            rows = self.panel["season"] == season
            typical = self.inputs[train].median()  # stands in for an input that is missing too
            model = ridge().fit(self.inputs[train].fillna(typical), truth[train])
            flow = np.expm1(model.predict(self.inputs[rows].fillna(typical)))
            self.results[key] = pd.Series(flow, index=self.panel.index[rows]).clip(lower=0)
        return self.results[key]

    def all_seasons(self, column: str, also_left_out: int | None = None) -> pd.Series:
        """Each season estimated without itself (and without `also_left_out`)."""
        seasons = [s for s in sorted(self.panel["season"].unique()) if s != also_left_out]
        extra = set() if also_left_out is None else {also_left_out}
        return pd.concat([self.estimate(column, s, frozenset({s} | extra)) for s in seasons])


def estimate_gauge(panel: pd.DataFrame, gauge: str, estimator: GaugeEstimator) -> pd.DataFrame:
    """The gauge's estimated inflow on every flood-season day, with an 80% range and the hidden real value."""
    column = f"{gauge}_inflow"
    truth = panel[column]
    frames = []
    for season, flow in estimator.all_seasons(column).groupby(lambda day: day.year):
        others = estimator.all_seasons(column, also_left_out=season)
        low, high = range_factors(others, truth.loc[others.index])
        frames.append(pd.DataFrame({"gauge_id": gauge, "observed_on": flow.index.date, "flow_cfs": flow.values,
                                    "low_cfs": flow.values * low, "high_cfs": flow.values * high,
                                    "truth_cfs": truth.loc[flow.index].values, "season": season}))
    return pd.concat(frames, ignore_index=True)


@dataclass
class GaugeOffForecaster:
    """Forecasts for one station and lead while `gauge` is off."""

    panel: pd.DataFrame
    gauge: str
    node: str
    lead: int
    design: Design  # with the gauge on; the model is trained on this
    estimator: GaugeEstimator

    def __post_init__(self):
        self.hidden_columns = [c for c in gauge_columns(self.gauge)
                               if f"{c}_lag1" in self.design.X.columns]

    def predict(self, season: int, left_out: frozenset[int], use_ridge: bool, fill: str) -> pd.Series:
        """Flow on every target day of `season`. `fill` is "estimate" or "average" (the training mean)."""
        train = ~self.design.season.isin(left_out)
        rows = self.design.season == season
        days = self.design.X.index[rows]
        inputs = self.design.X[rows].copy()
        last_reading = self.design.persistence_cfs[rows].copy()
        for column in self.hidden_columns:
            names = [c for c in inputs.columns if c.startswith(f"{column}_lag")]
            if fill == "average":
                inputs[names] = self.design.X.loc[train, names].mean().to_numpy()
            else:
                filled = self.panel[["season"]].assign(
                    **{column: self.estimator.estimate(column, season, left_out).reindex(self.panel.index)})
                inputs[names] = lagged(filled, column, self.lead).loc[days, names]
        if self.node == self.gauge:
            last_reading = np.expm1(inputs[f"{self.node}_inflow_lag1"])
        if not use_ridge:
            return last_reading
        known = inputs.notna().all(axis=1)
        model = ridge().fit(self.design.X[train], log_flow(self.design.truth_cfs[train]))
        return pd.Series(np.expm1(model.predict(inputs[known])), index=days[known]).reindex(days)


def forecast_gauge_off(panel: pd.DataFrame, edges: pd.DataFrame, gauge: str, estimator: GaugeEstimator) -> pd.DataFrame:
    """The dashboard's forecasts with `gauge` off, for every station that reads it, lead and season.

    Same columns as graph_ridge.forecast_all, so graph_ridge.skill_table can score it, plus `gauge_id`,
    `gauge_on_cfs` (the normal forecast) and `average_fill_cfs` (the forecast without an estimate).
    """
    frames = []
    for node in stations_reading(gauge, panel, edges):
        upstream_columns = upstream_inputs(node, edges, panel)
        for lead in LEADS:
            normal = forecast_node_lead(panel, node, lead, upstream_columns).rename(columns={"flow_cfs": "gauge_on_cfs"})
            design = build_design(panel, node, lead, upstream_columns)
            forecaster = GaugeOffForecaster(panel, gauge, node, lead, design, estimator)
            for season, rows in normal.groupby("season"):
                use_ridge = rows["model"].iloc[0] == MODEL_NAME  # the same choice as the normal forecast
                others = [s for s in sorted(design.season.unique()) if s != season]
                held_out = pd.concat([forecaster.predict(s, frozenset({s, season}), use_ridge, "estimate")
                                      for s in others])
                low, high = range_factors(held_out, design.truth_cfs.loc[held_out.index])
                flow = forecaster.predict(season, frozenset({season}), use_ridge, "estimate")
                average = forecaster.predict(season, frozenset({season}), use_ridge, "average")
                targets = pd.to_datetime(rows["target_on"])
                flow_cfs = flow.reindex(targets).to_numpy()
                frames.append(rows.assign(gauge_id=gauge, flow_cfs=flow_cfs, low_cfs=flow_cfs * low,
                                          high_cfs=flow_cfs * high, ridge_cfs=flow_cfs,
                                          average_fill_cfs=average.reindex(targets).to_numpy()))
    return pd.concat(frames, ignore_index=True).dropna(subset=["flow_cfs"])


def typical_error_pct(flow: pd.Series, truth: pd.Series) -> float:
    """Median size of the error, as a percentage of the real flow."""
    usable = flow.notna() & (truth > 0)
    return float(100 * ((flow - truth).abs() / truth)[usable].median())


def estimate_errors(estimates: pd.DataFrame) -> pd.DataFrame:
    """Per gauge: the estimate's typical error, and how far off it is on the highest 10% of days."""
    rows = []
    for gauge, group in estimates.dropna(subset=["truth_cfs"]).groupby("gauge_id"):
        high = group[group.truth_cfs >= group.truth_cfs.quantile(0.9)]
        rows.append({"gauge_id": gauge, "typical_error_pct": typical_error_pct(group.flow_cfs, group.truth_cfs),
                     "high_flow_bias_pct": float(100 * (high.flow_cfs.sum() / high.truth_cfs.sum() - 1)),
                     "seasons": int(group.season.nunique()), "days": len(group)})
    return pd.DataFrame(rows)


def forecast_errors(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Per gauge, station and lead: the forecast's typical error with the gauge on, estimated, and averaged."""
    rows = []
    for (gauge, node, lead), group in forecasts.groupby(["gauge_id", "node_id", "lead_days"]):
        rows.append({"gauge_id": gauge, "node_id": node, "lead_days": lead,
                     "gauge_on_error_pct": typical_error_pct(group.gauge_on_cfs, group.truth_cfs),
                     "estimated_error_pct": typical_error_pct(group.flow_cfs, group.truth_cfs),
                     "average_fill_error_pct": typical_error_pct(group.average_fill_cfs, group.truth_cfs)})
    return pd.DataFrame(rows)
