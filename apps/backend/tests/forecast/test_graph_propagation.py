import numpy as np
import pandas as pd

from app.forecast.graph_propagation import GraphResidualPropagation, upstream_feature


def history_of(values: np.ndarray, days: int = 7) -> pd.DataFrame:
    """History frame of a residual series: column k is the residual k days before the issue day."""
    series = pd.Series(values)
    return pd.DataFrame({k: series.shift(k) for k in range(1, days + 1)})


def test_upstream_feature_uses_the_newest_known_day_when_the_lag_is_short():
    history = history_of(np.arange(20.0))
    assert upstream_feature(history, travel_lag_days=1, lead=3).iloc[10] == 9.0     # day T-1
    assert upstream_feature(history, travel_lag_days=5, lead=3).iloc[10] == 7.0     # day D-5 = T-3


def test_fit_finds_the_travel_lag_and_gain_of_a_delayed_error():
    generator = np.random.default_rng(0)
    upstream_errors = generator.normal(size=600)
    downstream_errors = 0.7 * pd.Series(upstream_errors).shift(3).fillna(0).to_numpy()   # arrives 3 days later
    # at issue day T the downstream error to predict is that of day D = T (lead 1)
    histories = {"tarbela": history_of(upstream_errors)}
    graph = GraphResidualPropagation(["tarbela"], ridge_penalty=1e-6).fit(histories, 1, pd.Series(downstream_errors))
    assert graph.travel_lags["tarbela"] == 3
    assert np.isclose(graph.gains["tarbela"], 0.7, atol=0.02)


def test_correction_is_zero_without_known_upstream_residuals():
    histories = {"tarbela": pd.DataFrame({k: [np.nan] * 5 for k in range(1, 8)})}
    graph = GraphResidualPropagation(["tarbela"])
    graph.travel_lags, graph.gains = {"tarbela": 2}, {"tarbela": 0.5}
    assert (graph.correction(histories, 1) == 0).all()


def test_changing_the_upstream_residual_of_the_issue_day_or_later_changes_nothing():
    generator = np.random.default_rng(2)
    errors = generator.normal(size=100)
    changed = errors.copy()
    changed[60:] = 99.0                                   # days T = 60 onwards are rewritten
    graph = GraphResidualPropagation(["tarbela"])
    graph.travel_lags, graph.gains = {"tarbela": 2}, {"tarbela": 0.5}
    before = graph.correction({"tarbela": history_of(errors)}, 2)
    after = graph.correction({"tarbela": history_of(changed)}, 2)
    assert np.allclose(before.iloc[:61], after.iloc[:61])    # issue day 60 sees days up to 59 only
