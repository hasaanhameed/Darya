import numpy as np
import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.glofas_prior import PriorRidge, fit_prior, glofas_world_table
from app.forecast.targets import TARGET_BY_KEY


def gauge_table(n: int = 40, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    base = np.expm1(rng.uniform(9, 11, n))
    a = rng.normal(0, 1, n)
    frame = pd.DataFrame({"own_lag1": np.log1p(base), "a_x": a, "base_cfs": base}, index=pd.date_range("2024-01-01", periods=n))
    frame["obs_h1_cfs"] = np.expm1(np.log1p(base) + 0.3 * a + rng.normal(0, 0.02, n))
    return frame


def test_a_correct_prior_beats_plain_ridge_on_a_tiny_training_set():
    train, test = gauge_table(8, seed=1), gauge_table(200, seed=2)
    prior = pd.Series({"own_lag1": 0.0, "a_x": 0.3})
    error = lambda model: np.mean(np.abs(model.fit(train, 1).predict_cfs(test, 1) - test["obs_h1_cfs"]))
    assert error(PriorRidge(5.0, prior)) < error(Ridge(5.0))


def test_a_zero_prior_equals_plain_ridge():
    table = gauge_table(60)
    zero = pd.Series({"own_lag1": 0.0, "a_x": 0.0})
    assert np.allclose(PriorRidge(3.0, zero).fit(table, 1).predict_cfs(table, 1), Ridge(3.0).fit(table, 1).predict_cfs(table, 1))


def test_glofas_table_stops_before_the_gauge_years_and_prior_is_unit_consistent():
    days = pd.date_range("2015-01-01", "2023-12-31")
    rng = np.random.default_rng(0)
    discharge = pd.DataFrame({n: np.exp(rng.normal(7, 0.3, len(days))) for n in ("jinnah", "tarbela", "warsak", "ghazi_barotha", "chashma", "mangla")}, index=days)
    table = glofas_world_table(discharge, TARGET_BY_KEY["jinnah_outflow"], (1,))
    assert table.index.max() <= pd.Timestamp("2021-12-31")
    prior = fit_prior(table, 1, [10.0, 100.0])
    assert "own_lag1" in prior.index and "doy_sin" in prior.index
