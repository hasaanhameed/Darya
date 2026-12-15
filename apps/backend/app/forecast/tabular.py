"""One table of features and targets per target series, for the non-neural models (E1, and E4 inputs).

Rows are issue days T. Every input is read through `AsOfView.lagged`, so it was known at 08:00 PKT on T.
Flows are on a log1p scale. `base_cfs` is the last known value of the target series (day T-1) and is the
persistence forecast. The targets are the observed flows for days T, T+1 and T+2 (leads 1, 2 and 3).
"""

import numpy as np
import pandas as pd

from app.forecast.panel import AsOfView, target_day_values
from app.forecast.targets import MEASURED_NODES, Target, ancestors, measured_ancestors

LEADS = (1, 2, 3)
FEATURE_GROUPS = {"own", "dam", "upstream", "rain", "glofas", "satellite", "season"}
DEFAULT_GROUPS = {"own", "dam", "upstream", "season"}
S1_MAX_AGE_DAYS = 30


def log_flow(values):
    return np.log1p(values)


def add(columns: dict, name: str, values: pd.Series) -> None:
    columns[name] = values


def latest_pass(view: AsOfView, reach_id: str) -> tuple[pd.Series, pd.Series]:
    """The newest Sentinel-1 value known at each issue day, and its age in days (empty beyond 30 days)."""
    observed = view.observed[reach_id]
    seen_day = pd.Series(observed.index.where(observed.notna()), index=observed.index).ffill()
    value = observed.ffill().shift(view.minimum_lag)
    age = (observed.index.to_series() - seen_day.shift(view.minimum_lag)).dt.days
    return value.where(age <= S1_MAX_AGE_DAYS), age.where(age <= S1_MAX_AGE_DAYS)


def feature_columns(views: dict[str, AsOfView], target: Target, groups: set[str],
                    measured_nodes: list[str] = MEASURED_NODES) -> pd.DataFrame:
    """The inputs for one target series, one row per issue day."""
    columns: dict[str, pd.Series] = {}
    own_variable = views[target.variable]
    node = target.node_id
    if "own" in groups:
        for k in (1, 2, 3):
            columns[f"own_lag{k}"] = log_flow(own_variable.lagged(k)[node])
    if "dam" in groups:
        for variable in ("outflow_cfs", "inflow_cfs"):
            if variable != target.variable:
                for k in (1, 2):
                    columns[f"{variable}_lag{k}"] = log_flow(views[variable].lagged(k)[node])
        for k in (1, 2):
            columns[f"level_ft_lag{k}"] = views["level_ft"].lagged(k)[node]
    if "upstream" in groups:
        for upstream in measured_ancestors(node, measured_nodes):
            for k in (1, 2, 3):
                columns[f"{upstream}_outflow_lag{k}"] = log_flow(views["outflow_cfs"].lagged(k)[upstream])
    nodes_upstream = [node, *ancestors(node)]
    if "rain" in groups:
        for upstream in nodes_upstream:
            rain = {k: views["catchment_rainfall_mm"].lagged(k)[upstream] for k in (2, 3, 4)}
            columns[f"{upstream}_rain_lag2"] = rain[2]
            columns[f"{upstream}_rain_sum_lag2to4"] = rain[2] + rain[3] + rain[4]
    if "glofas" in groups:
        for upstream in nodes_upstream:
            for k in (5, 6):
                columns[f"{upstream}_glofas_lag{k}"] = log_flow(views["discharge_m3s"].lagged(k)[upstream])
    if "satellite" in groups:
        reach_ids = [r for r in views["flood_area_km2"].observed.columns
                     if r.split("_", 1)[1] in set(nodes_upstream) or r.endswith("_" + node)]
        for reach_id in reach_ids:
            value, age = latest_pass(views["flood_area_km2"], reach_id)
            columns[f"{reach_id}_flood_km2"] = np.log1p(value)
            columns[f"{reach_id}_pass_age_days"] = age
    if "season" in groups:
        day_of_year = own_variable.filled.index.dayofyear.to_numpy()
        columns["doy_sin"] = pd.Series(np.sin(2 * np.pi * day_of_year / 365.25), index=own_variable.filled.index)
        columns["doy_cos"] = pd.Series(np.cos(2 * np.pi * day_of_year / 365.25), index=own_variable.filled.index)
    return pd.DataFrame(columns)


def build_table(views: dict[str, AsOfView], target: Target, groups: set[str] = DEFAULT_GROUPS,
                measured_nodes: list[str] = MEASURED_NODES) -> pd.DataFrame:
    """Features, `base_cfs`, `prev_cfs` and `obs_h1..h3_cfs` for one target series. Rows without a last known value are dropped."""
    unknown = groups - FEATURE_GROUPS
    if unknown:
        raise ValueError(f"Unknown feature groups {unknown}")
    values = views[target.variable]
    table = feature_columns(views, target, groups, measured_nodes)
    table["base_cfs"] = values.lagged(values.minimum_lag)[target.node_id]     # the newest known day (T-1 unless a sensitivity run delays it)
    table["prev_cfs"] = values.lagged(values.minimum_lag + 1)[target.node_id]
    for lead in LEADS:
        table[f"obs_h{lead}_cfs"] = target_day_values(values.observed, lead)[target.node_id]
    return table[table["base_cfs"].notna()]


def target_delta(table: pd.DataFrame, lead: int) -> pd.Series:
    """What the models learn: log1p(observed) - log1p(last known)."""
    return log_flow(table[f"obs_h{lead}_cfs"]) - log_flow(table["base_cfs"])


def delta_to_cfs(table: pd.DataFrame, delta: np.ndarray) -> np.ndarray:
    return np.expm1(log_flow(table["base_cfs"].to_numpy()) + delta)


def measured_issue_days(views: dict[str, AsOfView]) -> pd.DatetimeIndex:
    """Issue days from the first to the last WAPDA day: the only days that can be scored."""
    flows = views["outflow_cfs"].observed[MEASURED_NODES]
    has_any = flows.notna().any(axis=1)
    return flows.index[has_any]
