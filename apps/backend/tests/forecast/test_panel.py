import numpy as np
import pandas as pd

from app.forecast.asof_window import input_rows
from app.forecast.long_table import add_available_at
from app.forecast.panel import AsOfView, minimum_lag_days, minimum_lags_by_variable
from app.forecast.reference_tables import read_data_availability


def days(*values):
    return pd.DataFrame({"a": values}, index=pd.date_range("2024-01-01", periods=len(values)))


def test_minimum_lags_follow_the_availability_table():
    lags = minimum_lags_by_variable()
    assert lags["outflow_cfs"] == 1          # 27 h after 00:00 UTC, issue at 03:00 UTC the next day
    assert lags["catchment_rainfall_mm"] == 2
    assert lags["discharge_m3s"] == 5
    assert lags["flood_area_km2"] == 3
    assert minimum_lag_days(3) == 0


def test_lagged_matches_the_row_level_as_of_filter():
    availability = read_data_availability()
    dates = pd.date_range("2024-03-01", periods=12)
    long = pd.DataFrame({"date": dates, "node_id": "x", "variable": "catchment_rainfall_mm",
                         "source": "imerg_late", "value": np.arange(12.0), "quality_flag": "ok"})
    long = add_available_at(long, availability)
    view = AsOfView(pd.DataFrame({"x": np.arange(12.0)}, index=dates), minimum_lags_by_variable()["catchment_rainfall_mm"])
    issue = pd.Timestamp("2024-03-10")
    known_days = set(input_rows(long.assign(unit="mm", ingested_at="", flags=""), issue.date(), 30)["date"])
    lagged_days = {issue - pd.Timedelta(days=k) for k in range(1, 12) if not np.isnan(view.lagged(k).loc[issue, "x"])}
    assert lagged_days == known_days


def test_lagged_refuses_lags_shorter_than_the_delay():
    view = AsOfView(days(1, 2, 3, 4, 5), minimum_lag=2)
    assert view.lagged(1).isna().all().all()
    assert view.lagged(2).iloc[3, 0] == 2


def test_short_gap_is_filled_only_once_the_closing_value_is_known():
    view = AsOfView(days(10, np.nan, np.nan, 40, 50), minimum_lag=1)
    # Issue on day index 3 (gap days 1 and 2 are before it; day 3's value 40 is not yet known at issue)
    assert np.isnan(view.lagged(1).iloc[3, 0])          # day 2 is still gap-filled by a value from day 3: not allowed
    assert view.lagged(1).iloc[4, 0] == 40               # day 3 observed, known on day 4
    assert view.lagged(2).iloc[4, 0] == 30               # day 2 filled; its closing value (day 3) was known on day 4
    assert view.lagged(3).iloc[3, 0] == 10               # day 0 was observed, so it is usable
    assert np.isnan(view.lagged(2).iloc[3, 0])           # day 1 is filled using day 3, which is not known at issue on day 3
