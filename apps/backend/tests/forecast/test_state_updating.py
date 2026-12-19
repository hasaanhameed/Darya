import numpy as np
import pandas as pd

from app.forecast.open_loop import by_target_day
from app.forecast.state_updating import (GainDecayUpdate, KalmanUpdate, corrected_cfs, residual_history,
                                         weighted_recent_residual)
from app.forecast.targets import TARGET_BY_KEY

TARGET = TARGET_BY_KEY["jinnah_outflow"]


def open_loop_guess(days) -> pd.Series:
    return pd.Series(np.log1p(900.0), index=days)      # a constant open-loop prediction for every day


def test_no_residual_uses_an_observation_from_the_issue_day_or_later(make_views, days):
    issue = pd.Timestamp("2024-06-10")
    before = residual_history(make_views(3), TARGET, by_target_day(open_loop_guess(days), 1))
    after = residual_history(make_views(3, rewrite_from=issue), TARGET, by_target_day(open_loop_guess(days), 1))
    assert before.loc[:issue].equals(after.loc[:issue])           # rows up to the issue day only saw days before it
    assert not before.loc[issue + pd.Timedelta(days=1)].equals(after.loc[issue + pd.Timedelta(days=1)])  # day T is seen the next day


def test_residual_of_day_t_minus_k_is_observed_minus_open_loop(make_views, days):
    views = make_views(4)
    history = residual_history(views, TARGET, by_target_day(open_loop_guess(days), 1))
    issue = pd.Timestamp("2024-03-05")
    observed = views["outflow_cfs"].observed.loc[issue - pd.Timedelta(days=2), "jinnah"]
    assert np.isclose(history.loc[issue, 2], np.log1p(observed) - np.log1p(900.0))


def test_weighted_recent_residual_weights_newer_days_more(make_views, days):
    history = pd.DataFrame({1: [1.0], 2: [0.0], 3: [0.0]})
    value = weighted_recent_residual(history, 3, 0.5).iloc[0]
    assert np.isclose(value, 1.0 / (1 + 0.5 + 0.25))


def test_weighted_recent_residual_skips_unknown_days(make_views, days):
    history = pd.DataFrame({1: [np.nan], 2: [2.0]})
    assert weighted_recent_residual(history, 2, 1.0).iloc[0] == 2.0


def test_gain_decay_update_recovers_a_known_gain(make_views, days):
    generator = np.random.default_rng(0)
    history = pd.DataFrame({1: generator.normal(size=300)})
    update = GainDecayUpdate(days=1, decay=1.0).fit(history, 0.6 * history[1])
    assert np.isclose(update.gain, 0.6)
    assert np.allclose(update.correction(history), 0.6 * history[1])


def test_kalman_update_estimates_a_steady_error_and_lets_it_fade_with_lead(make_views, days):
    history = pd.DataFrame({k: [0.5] for k in range(1, 8)})
    history = pd.concat([history] * 50, ignore_index=True)
    update = KalmanUpdate(noise_ratio=1.0)
    update.persistence = 0.9
    assert update.state_estimate(history).iloc[0] > 0.3
    assert update.correction(history, 3).iloc[0] < update.correction(history, 1).iloc[0]


def test_kalman_persistence_is_fitted_from_consecutive_residuals(make_views, days):
    generator = np.random.default_rng(1)
    older = generator.normal(size=500)
    history = pd.DataFrame({1: 0.8 * older, 2: older})
    assert np.isclose(KalmanUpdate().fit(history).persistence, 0.8)


def test_kalman_with_no_residuals_leaves_the_open_loop_unchanged(make_views, days):
    history = pd.DataFrame({k: [np.nan] for k in range(1, 8)})
    update = KalmanUpdate()
    update.persistence = 0.9
    assert update.correction(history, 1).iloc[0] == 0.0


def test_corrected_flow_is_never_negative(make_views, days):
    forecast = corrected_cfs(pd.Series([0.0]), pd.Series([-5.0]))
    assert forecast[0] == 0.0
