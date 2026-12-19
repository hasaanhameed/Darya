"""S1: temperature, snow and degree-day melt features per catchment (docs/PLAN_ROUND3.md).

Input is the daily per-point table from `scripts.ingest_openmeteo`. A feature for issue day T is read from day T - lag
or earlier (ERA5-Land arrives about 5 days late), so it was known at the issue time. Features are averaged over the
points of each catchment; degree-days are computed per point first, because melt is not linear in temperature.
"""

import numpy as np
import pandas as pd

from app.forecast.panel import target_day_values
from app.ingest.openmeteo.catchment_points import CATCHMENTS_OF_NODE

ERA5_LAG_DAYS = 5
MAX_SNOW_DEPTH_M = 3.0                  # ERA5-Land reports glacier ice as snow (33 m at Baltoro); depths are capped
MELT_START_MONTH = 3                    # cumulative degree-days count from 1 March
FEATURE_NAMES = ["temperature_c", "pdd7", "pdd30", "pdd_since_march", "snow_depth_m", "snow_depth_change7_m", "snowfall7_cm"]
DEGREE_DAY_NAMES = ["temperature_c", "pdd7", "pdd30", "pdd_since_march"]


def catchment_features(daily: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Per catchment, a table indexed by the day the weather happened with the columns of FEATURE_NAMES."""
    days = pd.date_range(daily["date"].min(), daily["date"].max(), freq="D")
    result = {}
    for catchment, rows in daily.groupby("catchment"):
        temperature = rows.pivot(index="date", columns="point", values="temperature_c").reindex(days)
        snowfall = rows.pivot(index="date", columns="point", values="snowfall_cm").reindex(days)
        depth = rows.pivot(index="date", columns="point", values="snow_depth_m").reindex(days).clip(upper=MAX_SNOW_DEPTH_M)
        degree_days = temperature.clip(lower=0)
        counted = degree_days.mul((days.month >= MELT_START_MONTH).astype(float), axis=0)
        since_march = counted.groupby(days.year).cumsum()
        result[catchment] = pd.DataFrame({
            "temperature_c": temperature.mean(axis=1), "pdd7": degree_days.rolling(7, min_periods=7).sum().mean(axis=1),
            "pdd30": degree_days.rolling(30, min_periods=30).sum().mean(axis=1), "pdd_since_march": since_march.mean(axis=1),
            "snow_depth_m": depth.mean(axis=1), "snow_depth_change7_m": (depth - depth.shift(7)).mean(axis=1),
            "snowfall7_cm": snowfall.rolling(7, min_periods=7).sum().mean(axis=1)}, index=days)
    return result


def issue_day_features(features: dict[str, pd.DataFrame], node: str, issue_days: pd.DatetimeIndex, names: list[str],
                       lag: int = ERA5_LAG_DAYS, placebo: bool = False) -> pd.DataFrame:
    """The features of the catchments upstream of `node`, as known at each issue day.

    With `placebo`, each value is taken from the same day of the neighbouring year (the year before, else the year after),
    so the seasonal cycle is kept and the real weather of that day is not."""
    columns = {}
    for catchment in CATCHMENTS_OF_NODE[node]:
        table = features[catchment][names]
        if placebo:
            table = table.shift(365).combine_first(table.shift(-365))
        known = table.shift(lag).reindex(issue_days)
        for name in names:
            columns[f"{catchment}_{name}"] = known[name]
    return pd.DataFrame(columns, index=issue_days)


def calendar_harmonics(issue_days: pd.DatetimeIndex, cycles: tuple[int, ...] = (2, 3, 4)) -> pd.DataFrame:
    """Day-of-year sine and cosine at 2, 3 and 4 cycles a year: a calendar-only stand-in for the melt features (control C2)."""
    angle = 2 * np.pi * issue_days.dayofyear.to_numpy() / 365.25
    return pd.DataFrame({f"{kind}{c}": f(c * angle) for c in cycles for kind, f in (("doy_sin", np.sin), ("doy_cos", np.cos))},
                        index=issue_days)


def add_long_leads(table: pd.DataFrame, observed: pd.DataFrame, node: str, leads: tuple[int, ...]) -> pd.DataFrame:
    """Add `obs_h<lead>_cfs` columns for leads beyond 3 (target day T + lead - 1)."""
    longer = table.copy()
    for lead in leads:
        longer[f"obs_h{lead}_cfs"] = target_day_values(observed, lead)[node].reindex(table.index)
    return longer
