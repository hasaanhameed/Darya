"""S2: rain inputs for the day being forecast, from an archived forecast or from reanalysis (docs/PLAN_ROUND3.md).

A model fitted on reanalysis rain ("perfect prognosis") is given the ECMWF forecast of that day when it is used.
For lead h the target day is D = T + h - 1. The two inputs are the rain of D and the rain of D and D - 1 together,
averaged over the points of the catchments upstream of the target.
"""

import pandas as pd

from app.ingest.openmeteo.catchment_points import CATCHMENTS_OF_NODE


def catchment_rain(daily: pd.DataFrame, node: str, column: str) -> pd.Series:
    """Daily rain (mm) of `column`, averaged over the points of the catchments upstream of `node`, indexed by date."""
    chosen = daily[daily["catchment"].isin(CATCHMENTS_OF_NODE[node])]
    return chosen.pivot_table(index="date", columns="point", values=column).mean(axis=1)


def rain_inputs(rain: pd.Series, issue_days: pd.DatetimeIndex, lead: int) -> pd.DataFrame:
    """For each issue day T: rain of the target day D = T + lead - 1, and of D plus D - 1."""
    days = pd.date_range(rain.index.min() - pd.Timedelta(days=5), rain.index.max() + pd.Timedelta(days=5), freq="D")
    rain = rain.reindex(days)
    target_day = rain.shift(-(lead - 1))
    day_before = rain.shift(-(lead - 2))
    return pd.DataFrame({"rain_target_day_mm": target_day, "rain_two_days_mm": target_day + day_before}).reindex(issue_days)


def day_of_year_mean(rain: pd.Series, before_year: int) -> pd.Series:
    """Mean rain for each day of the year over the years before `before_year`, as a daily series over all dates of `rain`."""
    past = rain[rain.index.year < before_year]
    means = past.groupby(past.index.dayofyear).mean()
    return pd.Series(means.reindex(rain.index.dayofyear).to_numpy(), index=rain.index)
