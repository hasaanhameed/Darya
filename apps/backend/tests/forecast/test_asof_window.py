import datetime as dt

import numpy as np
import pandas as pd
import pytest

from app.forecast.asof_window import (
    LeakageError,
    check_inputs_are_known,
    check_targets_are_unknown,
    fill_short_gaps,
    input_window,
    issue_time_utc,
    target_rows,
)
from app.forecast.long_table import add_available_at

AVAILABILITY = pd.DataFrame({
    "source": ["wapda_hydel_synopsis", "imerg_late"],
    "variable": ["outflow_cfs", "local_rainfall_mm"],
    "available_after_hours": [27, 38],
})
ISSUE_DATE = dt.date(2024, 8, 20)


def make_long(days: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily WAPDA outflow and IMERG rain at one node; each value equals its day of month."""
    parts = [
        pd.DataFrame({"date": days, "node_id": "tarbela", "variable": variable, "value": days.day.astype(float),
                      "source": source, "quality_flag": "ok"})
        for source, variable in [("wapda_hydel_synopsis", "outflow_cfs"), ("imerg_late", "local_rainfall_mm")]
    ]
    return add_available_at(pd.concat(parts, ignore_index=True), AVAILABILITY)


@pytest.fixture
def long() -> pd.DataFrame:
    return make_long(pd.date_range("2024-08-01", "2024-08-31"))


def test_issue_time_is_08_pkt():
    assert issue_time_utc(ISSUE_DATE) == pd.Timestamp("2024-08-20 03:00", tz="UTC")


def test_window_ends_with_last_reported_wapda_day(long):
    values, _ = input_window(long, ISSUE_DATE, window_days=5, max_gap_days=2)
    outflow = values[("tarbela", "outflow_cfs")]
    assert outflow.index[-1] == pd.Timestamp("2024-08-19")
    assert outflow.iloc[-1] == 19  # day T-1 is known at 08:00 PKT on day T


def test_window_hides_imerg_late_for_the_previous_day(long):
    values, missing = input_window(long, ISSUE_DATE, window_days=5, max_gap_days=2)
    rain = values[("tarbela", "local_rainfall_mm")]
    assert np.isnan(rain.loc["2024-08-19"])  # arrives at 14:00 UTC on the issue day
    assert missing.loc["2024-08-19", ("tarbela", "local_rainfall_mm")]
    assert rain.loc["2024-08-18"] == 18


def test_window_never_contains_values_from_the_issue_day_or_later(long):
    values, _ = input_window(long, ISSUE_DATE, window_days=30, max_gap_days=2)
    assert values.index.max() < pd.Timestamp(ISSUE_DATE)
    assert values.max().max() <= 19


def test_excluded_values_are_left_out_of_inputs(long):
    long.loc[long["date"] == "2024-08-15", "quality_flag"] = "exclude"
    values, missing = input_window(long, ISSUE_DATE, window_days=10, max_gap_days=0)
    assert missing.loc["2024-08-15", ("tarbela", "outflow_cfs")]
    assert np.isnan(values.loc["2024-08-15", ("tarbela", "outflow_cfs")])


def test_targets_are_days_t_to_t_plus_2(long):
    rows = target_rows(long, "tarbela", "outflow_cfs", ISSUE_DATE)
    assert list(rows["value"]) == [20, 21, 22]


def test_target_shifted_one_day_early_is_caught(long):
    """A target moved back by one day is the already-reported day T-1, so the harness must refuse it."""
    rows = target_rows(long, "tarbela", "outflow_cfs", ISSUE_DATE)
    shifted = long[long["date"].isin(rows["date"] - pd.Timedelta(days=1)) & (long["variable"] == "outflow_cfs")]
    with pytest.raises(LeakageError):
        check_targets_are_unknown(shifted, issue_time_utc(ISSUE_DATE))


def test_input_not_yet_available_is_caught(long):
    """The issue day's own WAPDA value is reported the next day, so using it as an input must fail."""
    issue_day_value = long[(long["date"] == pd.Timestamp(ISSUE_DATE)) & (long["variable"] == "outflow_cfs")]
    with pytest.raises(LeakageError):
        check_inputs_are_known(issue_day_value, issue_time_utc(ISSUE_DATE))


def test_fills_gaps_up_to_max_length():
    values = pd.DataFrame({"x": [1.0, np.nan, np.nan, 4.0]})
    assert list(fill_short_gaps(values, max_gap_days=2)["x"]) == [1, 2, 3, 4]


def test_leaves_longer_gaps_empty():
    values = pd.DataFrame({"x": [1.0, np.nan, np.nan, np.nan, 5.0]})
    assert fill_short_gaps(values, max_gap_days=2)["x"].isna().sum() == 3


def test_does_not_fill_the_end_of_the_window():
    values = pd.DataFrame({"x": [1.0, 2.0, np.nan]})
    assert np.isnan(fill_short_gaps(values, max_gap_days=2)["x"].iloc[-1])
