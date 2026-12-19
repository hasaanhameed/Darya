"""Daily panel of the frozen dataset, with the as-of rule built into every lag (plan 2.2, ADR-031).

`load_panel` gives one table per variable: rows are days, columns are node ids (or reach ids for
Sentinel-1), and values the model may use. Values with quality_flag "exclude" are empty.

The as-of rule is turned into a number per variable, `minimum_lag_days`: at the issue time on day T, the
newest day whose value is known is T - minimum_lag_days. `lagged` returns the value k days before the issue
day and refuses (empty) any k below that minimum. So a model that reads inputs only through `lagged`
cannot see the future.
"""

import math
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast.asof_window import ISSUE_HOUR_UTC
from app.forecast.dataset_freeze import read_frozen
from app.forecast.reference_tables import read_data_availability


def minimum_lag_days(available_after_hours: float) -> int:
    """Smallest k such that the value for day T-k is known at the issue time on day T (03:00 UTC)."""
    return math.ceil((available_after_hours - ISSUE_HOUR_UTC) / 24)


def minimum_lags_by_variable() -> dict[str, int]:
    availability = read_data_availability()
    return {row.variable: minimum_lag_days(row.available_after_hours) for row in availability.itertuples()}


def load_panel(dataset_file: Path) -> dict[str, pd.DataFrame]:
    """One day-by-node table per variable. Excluded values are left empty, never repaired."""
    long = read_frozen(dataset_file)
    long = long[long["quality_flag"] == "ok"]
    first_day, last_day = long["date"].min(), long["date"].max()
    days = pd.date_range(first_day, last_day, freq="D")
    panel = {}
    for variable, rows in long.groupby("variable"):
        table = rows.pivot(index="date", columns="node_id", values="value")
        panel[variable] = table.reindex(days)
    return panel


def fill_short_gaps(values: pd.DataFrame, max_gap_days: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fill gaps of up to max_gap_days between two known values by a straight line (ADR-034).

    Returns (filled, anchor_days). `anchor_days` is, for a filled day, how many days later the value
    that closes the gap arrives; it is 0 for observed days. A filled day may be used by a forecast
    only when that closing value was already known, which `lagged` checks.
    """
    filled = values.copy()
    anchors = pd.DataFrame(0, index=values.index, columns=values.columns, dtype=int)
    for column in values.columns:
        series = values[column].to_numpy(dtype=float)
        known = np.flatnonzero(~np.isnan(series))
        for left, right in zip(known[:-1], known[1:]):
            gap = right - left - 1
            if 0 < gap <= max_gap_days:
                steps = np.arange(1, gap + 1)
                filled.iloc[left + 1:right, filled.columns.get_loc(column)] = (
                    series[left] + (series[right] - series[left]) * steps / (gap + 1))
                anchors.iloc[left + 1:right, anchors.columns.get_loc(column)] = right - (left + steps)
    return filled, anchors


class AsOfView:
    """A variable's values plus what is needed to read them without leakage."""

    def __init__(self, values: pd.DataFrame, minimum_lag: int, max_gap_days: int = 2):
        self.minimum_lag = minimum_lag
        self.observed = values
        self.filled, self.anchor_days = fill_short_gaps(values, max_gap_days)

    def lagged(self, k: int) -> pd.DataFrame:
        """Value k days before each issue day (row), empty when it was not yet known at the issue time."""
        if k < self.minimum_lag:
            return pd.DataFrame(np.nan, index=self.filled.index, columns=self.filled.columns)
        value = self.filled.shift(k)
        anchor = self.anchor_days.shift(k)
        known = anchor <= (k - self.minimum_lag)
        return value.where(known)


def build_views(panel: dict[str, pd.DataFrame], max_gap_days: int = 2,
                lag_overrides: dict[str, int] | None = None) -> dict[str, AsOfView]:
    """`lag_overrides` replaces the minimum lag of named variables (used by sensitivity runs such as N2)."""
    lags = {**minimum_lags_by_variable(), **(lag_overrides or {})}
    return {variable: AsOfView(values, lags[variable], max_gap_days) for variable, values in panel.items()}


def target_day_values(values: pd.DataFrame, lead_days: int) -> pd.DataFrame:
    """The value being forecast at each issue day T for lead h: the value for day T+h-1 (ADR-031)."""
    return values.shift(-(lead_days - 1))
