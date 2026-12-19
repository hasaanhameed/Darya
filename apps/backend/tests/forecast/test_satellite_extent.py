import numpy as np
import pytest
import pandas as pd

from app.forecast import satellite_extent as extent


def long_rows(reach_id, day, flood_km2, water_km2, covered, flags=""):
    rows = []
    for variable, value in [("flood_area_km2", flood_km2), ("water_area_km2", water_km2), ("covered_fraction", covered)]:
        rows.append({"date": pd.Timestamp(day), "node_id": reach_id, "variable": variable, "value": value,
                     "source": extent.SENTINEL1_SOURCE, "quality_flag": "ok", "flags": flags})
    return rows


def passes_from(rows):
    return extent.read_reach_passes(pd.DataFrame(rows))


def test_read_reach_passes_reads_flags_and_derives_permanent_water():
    passes = passes_from(long_rows("a_b", "2022-07-01", 30.0, 50.0, 0.6, "partial_coverage;threshold_fallback"))
    row = passes.iloc[0]
    assert row["partial_coverage"] and row["threshold_fallback"]
    assert row["permanent_water_km2"] == 20.0


def test_full_coverage_passes_drops_partial_passes():
    passes = passes_from(long_rows("a_b", "2022-07-01", 1, 2, 0.95) + long_rows("a_b", "2022-07-05", 1, 2, 0.5))
    assert len(extent.full_coverage_passes(passes, 0.9)) == 1


def test_revisit_gaps_do_not_cross_years():
    rows = long_rows("a_b", "2022-07-01", 1, 2, 1) + long_rows("a_b", "2022-07-13", 1, 2, 1) + long_rows("a_b", "2023-06-01", 1, 2, 1)
    gaps = extent.revisit_gaps_days(passes_from(rows))
    assert gaps["gap_days"].tolist() == [12]


def test_find_implausible_passes_flags_flood_above_water_and_lone_spike():
    rows = long_rows("a_b", "2022-07-01", 10, 20, 1) + long_rows("a_b", "2022-07-05", 400, 410, 1) \
        + long_rows("a_b", "2022-07-09", 10, 20, 1) + long_rows("a_b", "2022-07-13", 30, 20, 1)
    problems = extent.find_implausible_passes(passes_from(rows), 0.9)
    assert set(problems["problem"]) == {"impossible_value", "lone_spike"}


def test_peak_ratio_compares_a_year_with_the_median_of_the_others():
    peaks = pd.DataFrame({"reach_id": ["a_b"] * 3, "year": [2022, 2023, 2024], "peak_flood_area_km2": [300.0, 100.0, 200.0]})
    ratio = extent.peak_ratio_to_other_years(peaks, 2022)
    assert ratio["ratio_to_other_years"].iloc[0] == 2.0


def test_glofas_conversion_to_cfs():
    assert extent.glofas_m3s_to_cfs(pd.DataFrame({"x": [10.0]}))["x"].iloc[0] == pytest.approx(353.147)


def test_isotonic_curve_never_decreases_and_is_flat_outside_training_range():
    flow = np.array([1.0, 2.0, 3.0, 4.0])
    curve = extent.fit_isotonic_curve(flow, np.array([5.0, 3.0, 8.0, 9.0]))
    predicted = extent.predict_isotonic_curve(curve, np.array([0.5, 1.5, 2.5, 3.5, 10.0]))
    assert (np.diff(predicted) >= 0).all() and predicted[0] == predicted[1] and predicted[-1] == 9.0


def test_loglog_line_recovers_a_power_law():
    flow = np.array([100.0, 1000.0, 10000.0])
    line = extent.fit_loglog_line(flow, np.expm1(2 * np.log(flow) / 10))
    assert np.allclose(extent.predict_loglog_line(line, flow), np.expm1(2 * np.log(flow) / 10))


def test_last_pass_uses_only_passes_known_three_days_earlier():
    passes = passes_from(long_rows("a_b", "2022-07-01", 10, 20, 1) + long_rows("a_b", "2022-07-03", 99, 100, 1)
                         + long_rows("a_b", "2022-07-04", 30, 40, 1))
    target = passes.copy()
    held = extent.last_pass_held_constant(target, passes, minimum_lag_days=3)
    # July 1: nothing known. July 3: nothing (July 1 is only 2 days old). July 4: July 1 value
    assert np.isnan(held[0]) and np.isnan(held[1]) and held[2] == 10


def test_last_pass_is_not_taken_from_the_previous_year():
    passes = passes_from(long_rows("a_b", "2022-10-30", 10, 20, 1) + long_rows("a_b", "2023-06-10", 30, 40, 1))
    assert np.isnan(extent.last_pass_held_constant(passes, passes, 3)[1])


def test_climatology_averages_passes_near_the_same_day_of_year():
    train = pd.DataFrame({"date": pd.to_datetime(["2022-07-10", "2023-07-14", "2024-09-01"]), "flood_area_km2": [10.0, 20.0, 500.0]})
    result = extent.climatology_for_days(train, pd.Series(pd.to_datetime(["2025-07-12"])), half_window_days=5)
    assert result[0] == 15.0


def test_score_prediction_of_a_perfect_forecast():
    scores = extent.score_prediction(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 3.0]))
    assert scores == {"rmse_km2": 0.0, "mae_km2": 0.0, "r2": 1.0}


def test_leave_one_year_out_never_trains_on_the_held_out_year():
    dates = pd.to_datetime([f"{year}-07-{day:02d}" for year in (2022, 2023, 2024) for day in range(1, 21, 2)])
    paired = pd.DataFrame({"reach_id": "a_b", "date": dates, "year": dates.year,
                           "flow_cfs": np.tile(np.arange(1, 11) * 1000.0, 3), "flood_area_km2": np.tile(np.arange(1, 11) * 10.0, 3)})
    paired.loc[paired["year"] == 2024, "flood_area_km2"] = 1e6  # the model for 2024 is fitted without it
    predictions = extent.leave_one_year_out_predictions(paired, paired, 3, 10)
    assert predictions[predictions["year"] == 2024]["isotonic_km2"].max() <= 100.0
