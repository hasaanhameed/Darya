import numpy as np
import pandas as pd

from app.forecast.forecast_rain import catchment_rain, day_of_year_mean, rain_inputs


def test_rain_inputs_read_the_target_day_and_the_day_before():
    rain = pd.Series(np.arange(10.0), index=pd.date_range("2025-01-01", periods=10))
    issue = pd.DatetimeIndex(["2025-01-05"])
    lead2 = rain_inputs(rain, issue, 2)   # target day = 6 Jan (value 5), day before = 5 Jan (value 4)
    assert lead2.loc[issue[0], "rain_target_day_mm"] == 5.0 and lead2.loc[issue[0], "rain_two_days_mm"] == 9.0
    lead1 = rain_inputs(rain, issue, 1)   # target day = 5 Jan (value 4), day before = 4 Jan (value 3)
    assert lead1.loc[issue[0], "rain_target_day_mm"] == 4.0 and lead1.loc[issue[0], "rain_two_days_mm"] == 7.0


def test_catchment_rain_averages_only_the_catchments_upstream_of_the_node():
    days = pd.date_range("2025-01-01", periods=2)
    daily = pd.DataFrame({"date": list(days) * 2, "point": ["a"] * 2 + ["b"] * 2, "catchment": ["jhelum"] * 2 + ["upper_indus"] * 2,
                          "rain_mm": [10.0, 10.0, 2.0, 2.0]})
    assert catchment_rain(daily, "tarbela", "rain_mm").tolist() == [2.0, 2.0]
    assert catchment_rain(daily, "chashma", "rain_mm").tolist() == [6.0, 6.0]


def test_day_of_year_mean_uses_only_earlier_years():
    days = pd.date_range("2024-01-01", "2026-12-31")
    rain = pd.Series(np.where(days.year == 2026, 100.0, 1.0), index=days)
    assert day_of_year_mean(rain, 2026).loc["2026-03-01"] == 1.0
