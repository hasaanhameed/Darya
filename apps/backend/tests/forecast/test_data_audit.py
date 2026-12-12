import numpy as np
import pandas as pd

from app.forecast.data_audit import lagged_correlations, monthly_volume_ratio, withdrawal_by_month


def test_lagged_correlations_finds_a_known_travel_time():
    days = pd.date_range("2023-06-01", "2023-09-30")
    upstream = pd.Series(np.random.default_rng(0).normal(size=len(days)).cumsum(), index=days)
    downstream = upstream.shift(3, freq="D").reindex(days)  # arrives 3 days later
    correlations = lagged_correlations(upstream, downstream, max_lag_days=6, months=[6, 7, 8, 9])
    assert correlations.idxmax() == 3


def test_monthly_volume_ratio_is_one_when_flow_passes_unchanged():
    days = pd.date_range("2024-01-01", "2024-03-31")
    flow = pd.Series(100.0, index=days)
    assert (monthly_volume_ratio(flow, [flow / 2, flow / 2]) == 1).all()


def test_monthly_volume_ratio_skips_months_with_few_days():
    days = pd.date_range("2024-01-01", "2024-02-10")
    flow = pd.Series(100.0, index=days)
    assert list(monthly_volume_ratio(flow, [flow]).index) == [pd.Timestamp("2024-01-01")]


def test_withdrawal_is_inflow_minus_outflow():
    long = pd.DataFrame({
        "date": pd.to_datetime(["2024-07-01", "2024-07-01"]), "node_id": "jinnah",
        "variable": ["inflow_cfs", "outflow_cfs"], "value": [300000.0, 280000.0],
        "source": "wapda_hydel_synopsis", "quality_flag": "ok",
    })
    withdrawal = withdrawal_by_month(long)
    assert withdrawal.loc[0, "median"] == 20000
    assert withdrawal.loc[0, "month"] == 7
