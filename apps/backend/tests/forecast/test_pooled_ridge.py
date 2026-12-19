import numpy as np
import pandas as pd

from app.forecast.pooled_ridge import shared_table, stacked_rows


def default_table(with_upstream: bool) -> pd.DataFrame:
    days = pd.date_range("2024-01-01", periods=4)
    t = pd.DataFrame({"own_lag1": np.log1p(1000.0), "own_lag2": np.log1p(900.0), "own_lag3": np.log1p(800.0),
                      "inflow_cfs_lag1": np.log1p(1100.0), "inflow_cfs_lag2": np.log1p(1000.0),
                      "level_ft_lag1": [10.0, 11.0, 12.0, 13.0], "level_ft_lag2": [9.0, 10.0, 11.0, 12.0],
                      "doy_sin": 0.0, "doy_cos": 1.0, "base_cfs": 1000.0, "prev_cfs": 900.0, "obs_h1_cfs": 1010.0}, index=days)
    if with_upstream:
        for k in (1, 2, 3):
            t[f"a_outflow_lag{k}"] = np.log1p(300.0)
            t[f"b_outflow_lag{k}"] = np.log1p(700.0)
    return t


def test_upstream_flows_are_summed_and_taken_relative_to_the_last_known_flow():
    shared = shared_table(default_table(True))
    assert np.isclose(shared["upstream1"].iloc[0], 0.0, atol=1e-3) and shared["has_upstream"].iloc[0] == 1.0
    headwater = shared_table(default_table(False))
    assert (headwater["upstream2"] == 0).all() and headwater["has_upstream"].iloc[0] == 0.0


def test_stacked_rows_mark_each_series():
    tables = {"x": shared_table(default_table(True)), "y": shared_table(default_table(False))}
    stacked = stacked_rows(tables, 1, lambda t: t.index)
    assert len(stacked) == 8 and stacked["series_x"].sum() == 4
