import numpy as np
import pandas as pd

from app.forecast.seasonal_change import seasonal_change_column, seasonal_change_curve


def yearly_table(rise_in_july: float) -> pd.DataFrame:
    days = pd.date_range("2015-01-01", "2020-12-31")
    base = np.full(len(days), 1000.0)
    target = np.where(days.month == 7, base * np.exp(rise_in_july), base)
    return pd.DataFrame({"base_cfs": base, "obs_h7_cfs": target}, index=days)


def test_curve_shows_the_seasonal_rise_and_is_flat_elsewhere():
    curve = seasonal_change_curve(yearly_table(0.5), 7)
    assert curve.loc[196] > 0.4 and abs(curve.loc[30]) < 0.01      # day 196 is mid-July


def test_curve_ignores_target_days_after_the_cut_off():
    table = yearly_table(0.5)
    curve = seasonal_change_curve(table, 7, last_target_day=pd.Timestamp("2016-12-31"))
    assert curve.loc[196] > 0.4                                        # two Julys are still used


def test_column_reads_the_curve_and_the_placebo_shifts_it_half_a_year():
    curve = pd.Series(np.arange(1, 367, dtype=float), index=range(1, 367))
    days = pd.DatetimeIndex(["2025-01-10"])
    assert seasonal_change_column(curve, days).iloc[0] == 10.0
    assert seasonal_change_column(curve, days, 180).iloc[0] == 190.0
