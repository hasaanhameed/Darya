import datetime as dt

import numpy as np
import pandas as pd
import pytest

from app.forecast.graph_ridge import (MODEL_NAME, build_panel, forecast_node_lead, lagged, pnse, skill_table,
                                      upstream_inputs)

SEASONS = [2020, 2021, 2022]
EDGES = pd.DataFrame({"upstream_node_id": ["up", "dark", "mid"], "downstream_node_id": ["dark", "mid", "down"]})


def synthetic_rows() -> pd.DataFrame:
    """'down' repeats 'up' two days later; 'dark' has no data; 'mid' has a little."""
    rng = np.random.default_rng(0)
    rows = []
    for season in SEASONS:
        days = pd.date_range(f"{season}-07-01", f"{season}-10-31")
        up = 100_000 + np.cumsum(rng.normal(0, 8_000, len(days))).clip(-60_000, None)
        down = np.r_[up[:2], up[:-2]]
        for i, day in enumerate(days):
            rows.append({"node_id": "up", "observed_on": day.date(), "inflow_cfs": up[i], "outflow_cfs": up[i]})
            rows.append({"node_id": "down", "observed_on": day.date(), "inflow_cfs": down[i], "outflow_cfs": None})
            if i < 10:
                rows.append({"node_id": "mid", "observed_on": day.date(), "inflow_cfs": 5.0, "outflow_cfs": None})
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def panel():
    return build_panel(synthetic_rows())


def test_panel_has_one_row_per_flood_season_day(panel):
    assert len(panel) == 3 * 123
    assert {"up_inflow", "up_outflow", "down_inflow"} <= set(panel.columns)


def test_upstream_inputs_pass_through_nodes_without_enough_data(panel):
    # above 'down' are 'mid' (too few days) and then 'dark' (no data): no usable gauge one step up
    # above 'mid' is 'dark', which is passed through to 'up'
    assert upstream_inputs("down", EDGES, panel) == []
    assert upstream_inputs("mid", EDGES, panel) == ["up_outflow"]


def test_lags_never_reach_into_the_previous_season(panel):
    lags = lagged(panel, "up_inflow", lead=1)
    first_day_2021 = pd.Timestamp("2021-07-01")
    assert lags.loc[first_day_2021].isna().all()
    assert lags.loc[pd.Timestamp("2021-07-08"), "up_inflow_lag7"] == pytest.approx(
        np.log1p(panel.loc[pd.Timestamp("2021-07-01"), "up_inflow"]))


def test_ridge_with_the_upstream_gauge_beats_persistence(panel):
    edges = pd.DataFrame({"upstream_node_id": ["up"], "downstream_node_id": ["down"]})
    forecasts = forecast_node_lead(panel, "down", lead=2, upstream_columns=upstream_inputs("down", edges, panel))
    assert (forecasts.model == MODEL_NAME).all()
    assert pnse(forecasts.flow_cfs, forecasts.truth_cfs, forecasts.persistence_cfs) > 0.5


def test_forecast_is_issued_lead_minus_one_days_before_its_target(panel):
    forecasts = forecast_node_lead(panel, "up", lead=3, upstream_columns=[])
    gap = pd.to_datetime(forecasts.target_on) - pd.to_datetime(forecasts.issued_on)
    assert (gap == pd.Timedelta(days=2)).all()


def test_range_brackets_the_forecast(panel):
    forecasts = forecast_node_lead(panel, "up", lead=1, upstream_columns=[])
    assert (forecasts.low_cfs <= forecasts.flow_cfs).all() and (forecasts.flow_cfs <= forecasts.high_cfs).all()


def test_skill_table_reports_coverage_of_the_80_percent_range(panel):
    forecasts = forecast_node_lead(panel, "up", lead=1, upstream_columns=[])
    skill = skill_table(forecasts, pd.Series({"up": 1e12}))
    assert 0.6 < skill.loc[0, "range_coverage"] < 0.95
    assert skill.loc[0, "flood_days"] == 0
