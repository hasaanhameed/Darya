import datetime as dt

import pandas as pd

from app.twin.copied_row import (
    without_copied_readings,
    without_estimates_from_copied_readings,
    without_forecasts_from_copied_readings,
)

AUG_30, AUG_31, SEP_1, SEP_2 = (dt.date(2022, 8, 30) + dt.timedelta(days=i) for i in range(4))


def test_only_the_copied_day_is_left_out_and_only_at_the_four_stations():
    readings = pd.DataFrame({"node_id": ["guddu", "guddu", "guddu", "chashma"],
                             "observed_on": [AUG_30, AUG_31, SEP_1, AUG_31]})
    kept = without_copied_readings(readings)
    assert list(zip(kept.node_id, kept.observed_on)) == [("guddu", AUG_30), ("guddu", SEP_1), ("chashma", AUG_31)]


def test_forecasts_issued_the_morning_after_the_copied_day_are_left_out():
    forecasts = pd.DataFrame({"node_id": ["guddu", "guddu", "guddu", "chashma"],
                              "issued_on": [AUG_31, SEP_1, SEP_2, SEP_1]})
    kept = without_forecasts_from_copied_readings(forecasts)
    assert list(zip(kept.node_id, kept.issued_on)) == [("guddu", AUG_31), ("guddu", SEP_2), ("chashma", SEP_1)]


def test_estimates_on_the_copied_day_are_left_out():
    estimates = pd.DataFrame({"gauge_id": "taunsa", "observed_on": [AUG_30, AUG_31, SEP_1]})
    assert without_estimates_from_copied_readings(estimates).observed_on.tolist() == [AUG_30, SEP_1]
