import datetime as dt

import pandas as pd

from app.twin.node_readings import latest_value, readings_by_node_and_day

READINGS = readings_by_node_and_day(pd.DataFrame({
    "node_id": ["sukkur"] * 3,
    "observed_on": [dt.date(2022, 8, 18), dt.date(2022, 8, 19), dt.date(2022, 8, 20)],
    "inflow_cfs": [300_000.0, 320_000.0, None],
    "outflow_cfs": [None, None, None],
    "level_ft": [None, None, None],
    "source": ["FFC annual flood report"] * 3,
}))


def test_latest_value_skips_a_missing_day_and_says_when_it_was_measured():
    reading = latest_value(READINGS, "sukkur", "inflow_cfs", dt.date(2022, 8, 20))
    assert reading == {"value": 320_000.0, "observed_at": "2022-08-19", "source": "FFC annual flood report",
                       "kind": "measured"}


def test_latest_value_never_looks_ahead_of_the_day():
    assert latest_value(READINGS, "sukkur", "inflow_cfs", dt.date(2022, 8, 18))["value"] == 300_000.0


def test_latest_value_is_none_when_too_old():
    assert latest_value(READINGS, "sukkur", "inflow_cfs", dt.date(2022, 8, 25)) is None
