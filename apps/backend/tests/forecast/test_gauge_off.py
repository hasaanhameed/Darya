import numpy as np
import pandas as pd
import pytest

from app.forecast.gauge_off import GaugeEstimator, estimate_gauge, forecast_errors, forecast_gauge_off, stations_reading
from app.forecast.graph_ridge import build_panel

EDGES = pd.DataFrame({"upstream_node_id": ["top", "middle", "bottom"],
                      "downstream_node_id": ["middle", "bottom", "last"]})


@pytest.fixture(scope="module")
def panel():
    """Water passes top, middle, bottom and last, one day apart."""
    rng = np.random.default_rng(0)
    rows = []
    for season in [2020, 2021, 2022]:
        days = pd.date_range(f"{season}-07-01", f"{season}-10-31")
        wave = 200_000 + 80_000 * np.sin(np.arange(len(days)) / 6 + season) + rng.normal(0, 8_000, len(days)).cumsum()
        for delay, node in enumerate(["top", "middle", "bottom", "last"]):
            flow = pd.Series(wave).shift(delay).bfill().clip(lower=20_000)
            rows += [{"node_id": node, "observed_on": day.date(), "inflow_cfs": f, "outflow_cfs": f}
                     for day, f in zip(days, flow)]
    return build_panel(pd.DataFrame(rows))


@pytest.fixture(scope="module")
def forecasts(panel):
    return forecast_gauge_off(panel, EDGES, "middle", GaugeEstimator(panel, "middle", EDGES))


def test_only_the_gauge_and_the_station_directly_below_read_it(panel):
    assert stations_reading("middle", panel, EDGES) == ["middle", "bottom"]


def test_estimate_is_close_to_the_hidden_readings(panel):
    estimates = estimate_gauge(panel, "middle", GaugeEstimator(panel, "middle", EDGES))
    error = (estimates.flow_cfs / estimates.truth_cfs - 1).abs()
    assert error.median() < 0.05


def test_hidden_readings_of_the_forecast_season_never_reach_the_estimate(panel):
    changed = panel.copy()
    season = changed["season"] == 2022
    changed.loc[season, ["middle_inflow", "middle_outflow"]] = 1.0
    left_out = frozenset({2022})
    before = GaugeEstimator(panel, "middle", EDGES).estimate("middle_inflow", 2022, left_out)
    after = GaugeEstimator(changed, "middle", EDGES).estimate("middle_inflow", 2022, left_out)
    pd.testing.assert_series_equal(before, after)


def test_the_gauges_own_forecast_is_far_better_from_an_estimate_than_from_its_average(forecasts):
    errors = forecast_errors(forecasts).set_index(["node_id", "lead_days"]).loc[("middle", 1)]
    assert errors.estimated_error_pct < errors.average_fill_error_pct / 2


def test_estimate_reads_the_release_directly_upstream_but_never_the_gauge_itself(panel):
    inputs = GaugeEstimator(panel, "middle", EDGES).inputs.columns
    assert {"top_outflow_0", "top_outflow_10"} <= set(inputs)
    assert not any(column.startswith(("middle_", "last_outflow")) for column in inputs)
