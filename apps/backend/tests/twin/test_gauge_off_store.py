import datetime as dt

import pandas as pd
import pytest

from app.twin.gauge_off_store import GaugeOffTables, switch_off
from app.twin.node_readings import latest_value
from tests.routes.test_dashboard_routes import FIRST, fake_store

ISSUED = FIRST + dt.timedelta(days=1)


@pytest.fixture
def tables() -> GaugeOffTables:
    estimates = pd.DataFrame({"gauge_id": "guddu", "observed_on": [FIRST], "flow_cfs": [222_000.0],
                              "low_cfs": [200_000.0], "high_cfs": [240_000.0], "truth_cfs": [280_000.0]})
    forecasts = pd.DataFrame({"gauge_id": "guddu", "node_id": "guddu", "issued_on": [ISSUED], "lead_days": [1],
                              "target_on": [ISSUED], "model": "graph_ridge", "flow_cfs": [230_000.0],
                              "low_cfs": [200_000.0], "high_cfs": [260_000.0]})
    skill = pd.DataFrame({"gauge_id": "guddu", "node_id": "guddu", "lead_days": [1], "served_pnse": [-1.0],
                          "seasons": 9, "days": 1000, "range_coverage": 0.8, "flood_range_coverage": 0.6})
    return GaugeOffTables(estimates, forecasts, skill, pd.DataFrame({"gauge_id": ["guddu"]}),
                          pd.DataFrame({"gauge_id": ["guddu"]}))


def test_the_gauges_readings_are_replaced_by_the_estimate(tables):
    simulated = switch_off(fake_store(), tables, "guddu")
    reading = latest_value(simulated.reading_lookup, "guddu", "inflow_cfs", FIRST)
    assert (reading["value"], reading["kind"]) == (222_000.0, "estimated")


def test_the_real_readings_stay_available_for_comparison(tables):
    simulated = switch_off(fake_store(), tables, "guddu")
    reading = latest_value(simulated.measured_lookup, "guddu", "inflow_cfs", FIRST)
    assert (reading["value"], reading["kind"]) == (280_000.0, "measured")


def test_forecasts_that_read_the_gauge_are_replaced(tables):
    simulated = switch_off(fake_store(), tables, "guddu")
    assert simulated.forecasts.flow_cfs.tolist() == [230_000.0]


def test_the_original_store_is_not_changed(tables):
    store = fake_store()
    switch_off(store, tables, "guddu")
    assert latest_value(store.reading_lookup, "guddu", "inflow_cfs", FIRST)["kind"] == "measured"
