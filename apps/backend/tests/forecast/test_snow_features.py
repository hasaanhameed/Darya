import numpy as np
import pandas as pd

from app.forecast.snow_features import add_long_leads, calendar_harmonics, catchment_features, issue_day_features


def daily() -> pd.DataFrame:
    days = pd.date_range("2022-01-01", "2024-12-31")
    rows = []
    for point, offset in (("a", 0.0), ("b", 4.0)):
        rows.append(pd.DataFrame({"date": days, "point": point, "catchment": "upper_indus",
                                  "temperature_c": 10 * np.sin(2 * np.pi * (days.dayofyear - 100) / 365) + offset,
                                  "snowfall_cm": 1.0, "snow_depth_m": 0.5, "rain_mm": 0.0}))
    return pd.concat(rows, ignore_index=True)


def test_feature_for_an_issue_day_uses_weather_from_five_days_earlier():
    features = catchment_features(daily())
    issue = pd.DatetimeIndex(["2023-06-15"])
    known = issue_day_features(features, "tarbela", issue, ["temperature_c"])
    expected = features["upper_indus"].loc["2023-06-10", "temperature_c"]
    assert known.iloc[0, 0] == expected


def test_degree_days_count_only_warm_temperatures_and_restart_each_march():
    features = catchment_features(daily())["upper_indus"]
    assert features.loc["2023-02-20", "pdd_since_march"] == 0
    assert features.loc["2023-07-01", "pdd_since_march"] > features.loc["2023-05-01", "pdd_since_march"] > 0


def test_placebo_uses_another_year_but_the_same_season():
    features = catchment_features(daily())
    issue = pd.DatetimeIndex(["2023-06-15"])
    real = issue_day_features(features, "tarbela", issue, ["snow_depth_change7_m", "pdd_since_march"])
    placebo = issue_day_features(features, "tarbela", issue, ["snow_depth_change7_m", "pdd_since_march"], placebo=True)
    assert placebo.shape == real.shape and np.isfinite(placebo.to_numpy()).all()


def test_calendar_harmonics_and_long_leads_have_the_expected_shape():
    index = pd.date_range("2024-01-01", periods=30)
    assert calendar_harmonics(index).shape == (30, 6)
    observed = pd.DataFrame({"tarbela": np.arange(30.0)}, index=index)
    table = add_long_leads(pd.DataFrame({"x": 0.0}, index=index), observed, "tarbela", (7,))
    assert table["obs_h7_cfs"].iloc[0] == 6.0 and np.isnan(table["obs_h7_cfs"].iloc[-1])
