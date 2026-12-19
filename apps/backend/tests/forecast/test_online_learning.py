import numpy as np
import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.online_learning import WeightedRidge, known_rows, online_frame


def table(n: int = 900, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.date_range("2023-01-01", periods=n)
    base = np.expm1(rng.uniform(9, 11, n))
    a = rng.normal(0, 1, n)
    frame = pd.DataFrame({"own_lag1": np.log1p(base), "a_x": a, "base_cfs": base}, index=days)
    frame["obs_h2_cfs"] = np.expm1(np.log1p(base) + 0.3 * a + rng.normal(0, 0.02, n))
    return frame


def test_weights_of_one_give_the_plain_ridge():
    t = table(200)
    assert np.allclose(WeightedRidge(5.0, np.ones(200)).fit(t, 2).predict_cfs(t, 2), Ridge(5.0).fit(t, 2).predict_cfs(t, 2))


def test_known_rows_end_before_the_issue_day():
    t = table(100)
    known = known_rows(t, 2, pd.Timestamp("2023-02-01"))
    assert (known.index + pd.Timedelta(days=1)).max() < pd.Timestamp("2023-02-01")


def test_online_forecasts_cover_the_test_year_and_train_on_more_rows_later():
    frame = online_frame(table(), "s", 2025, 2, [1.0, 10.0])
    assert frame["fold_year"].eq(2025).all() and frame["train_rows"].is_monotonic_increasing
