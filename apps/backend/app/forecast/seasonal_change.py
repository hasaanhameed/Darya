"""S4: the typical seasonal change in log flow over a lead, as one input column (docs/PLAN_ROUND5.md).

For an issue day T the change is log1p(flow of target day T + lead - 1) - log1p(last known flow). Averaging it over past
years for the same day of year, with a window of +-7 days, gives a smooth seasonal curve with one value per day of year.
"""

import numpy as np
import pandas as pd

SMOOTHING_DAYS = 7
DAYS_IN_YEAR = 366
PLACEBO_SHIFT_DAYS = 180


def seasonal_change_curve(table: pd.DataFrame, lead: int, last_target_day: pd.Timestamp | None = None) -> pd.Series:
    """Mean log change over `lead` by day of year (1 to 366), from rows whose target day is on or before `last_target_day`."""
    rows = table[table[f"obs_h{lead}_cfs"].notna() & table["base_cfs"].notna()]
    if last_target_day is not None:
        rows = rows[rows.index + pd.Timedelta(days=lead - 1) <= last_target_day]
    change = np.log1p(rows[f"obs_h{lead}_cfs"]) - np.log1p(rows["base_cfs"])
    by_day = change.groupby(rows.index.dayofyear).mean().reindex(range(1, DAYS_IN_YEAR + 1))
    wrapped = pd.concat([by_day.iloc[-SMOOTHING_DAYS:], by_day, by_day.iloc[:SMOOTHING_DAYS]]).to_numpy()
    window = 2 * SMOOTHING_DAYS + 1
    smoothed = pd.Series(wrapped).rolling(window, center=True, min_periods=1).mean().to_numpy()[SMOOTHING_DAYS:-SMOOTHING_DAYS]
    return pd.Series(smoothed, index=by_day.index)


def seasonal_change_column(curve: pd.Series, issue_days: pd.DatetimeIndex, shift_days: int = 0) -> pd.Series:
    """The curve read at each issue day's day of year (optionally shifted, for the placebo control)."""
    day_of_year = (issue_days.dayofyear.to_numpy() - 1 + shift_days) % DAYS_IN_YEAR + 1
    return pd.Series(curve.reindex(day_of_year).to_numpy(), index=issue_days, name="seasonal_change_log")
