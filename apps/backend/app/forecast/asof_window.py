"""Build model inputs and targets as of a forecast's issue time, so no future data leaks in (plan 2.2).

A forecast is issued at 08:00 PKT (03:00 UTC) on day T (ADR-031).
- Inputs: values from the long table whose `available_at` is at or before the issue time, and whose
  `quality_flag` is "ok", over the `window_days` days before T.
- Targets: leads 1, 2 and 3 are the values for days T, T+1 and T+2.

Each step has a check that raises LeakageError, so tests can show the rules are enforced.
"""

import datetime as dt

import pandas as pd

ISSUE_HOUR_UTC = 3  # 08:00 PKT
LEADS_DAYS = (1, 2, 3)


class LeakageError(Exception):
    """An input was not yet known at the issue time, or a target was already known."""


def issue_time_utc(issue_date: dt.date) -> pd.Timestamp:
    return pd.Timestamp(issue_date, tz="UTC") + pd.Timedelta(hours=ISSUE_HOUR_UTC)


def target_date(issue_date: dt.date, lead_days: int) -> pd.Timestamp:
    """Lead 1 is the issue day itself, whose value is first reported the next day (ADR-031)."""
    return pd.Timestamp(issue_date) + pd.Timedelta(days=lead_days - 1)


def check_inputs_are_known(rows: pd.DataFrame, issue_time: pd.Timestamp) -> None:
    late = rows[rows["available_at"] > issue_time]
    if len(late):
        raise LeakageError(f"{len(late)} input values were not available at {issue_time}")


def check_targets_are_unknown(rows: pd.DataFrame, issue_time: pd.Timestamp) -> None:
    known = rows[rows["available_at"] <= issue_time]
    if len(known):
        raise LeakageError(f"{len(known)} target values were already known at {issue_time}")


def input_rows(long: pd.DataFrame, issue_date: dt.date, window_days: int) -> pd.DataFrame:
    """Long-table rows a forecaster could see at the issue time, within the input window."""
    issue_time = issue_time_utc(issue_date)
    first_day = pd.Timestamp(issue_date) - pd.Timedelta(days=window_days)
    rows = long[
        (long["available_at"] <= issue_time)
        & (long["quality_flag"] == "ok")
        & (long["date"] >= first_day)
        & (long["date"] < pd.Timestamp(issue_date))
    ]
    check_inputs_are_known(rows, issue_time)
    return rows


def fill_short_gaps(values: pd.DataFrame, max_gap_days: int) -> pd.DataFrame:
    """Fill gaps of up to max_gap_days by a straight line, only between two known values (ADR-034).

    Longer gaps and gaps at the start or end of the window stay empty.
    """
    def fill_column(column: pd.Series) -> pd.Series:
        missing = column.isna()
        # Each run of missing days shares a group with the known day before it; count its missing days
        gap_length = missing.groupby((~missing).cumsum()).transform("sum")
        return column.interpolate(limit_area="inside").mask(missing & (gap_length > max_gap_days))

    return values.apply(fill_column)


def input_window(long: pd.DataFrame, issue_date: dt.date, window_days: int,
                 max_gap_days: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The input window as a wide table (one row per day, one column per node and variable).

    Returns the values, with short gaps filled, and a table that is True where the original value
    was missing, so models can be told which values were filled or absent.
    """
    rows = input_rows(long, issue_date, window_days)
    days = pd.date_range(end=pd.Timestamp(issue_date) - pd.Timedelta(days=1), periods=window_days)
    wide = rows.pivot(index="date", columns=["node_id", "variable"], values="value").reindex(days)
    return fill_short_gaps(wide, max_gap_days), wide.isna()


def target_rows(long: pd.DataFrame, node_id: str, variable: str, issue_date: dt.date) -> pd.DataFrame:
    """The rows holding the values to forecast at leads 1-3. Excluded or missing days give no row."""
    dates = [target_date(issue_date, lead) for lead in LEADS_DAYS]
    rows = long[
        (long["node_id"] == node_id)
        & (long["variable"] == variable)
        & (long["quality_flag"] == "ok")
        & (long["date"].isin(dates))
    ]
    check_targets_are_unknown(rows, issue_time_utc(issue_date))
    return rows
