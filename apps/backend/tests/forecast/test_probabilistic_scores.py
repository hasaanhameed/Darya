import numpy as np
from scipy import stats

from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.probabilistic_scores import (block_bootstrap_ratio, cdf_at, crps_from_quantiles, pit_values,
                                               ranked_probability_score)


def normal_quantiles(mean, std, rows=1):
    return np.tile(stats.norm.ppf(QUANTILE_LEVELS, mean, std), (rows, 1))


def test_crps_of_quantiles_matches_the_normal_closed_form():
    y = np.array([0.7])
    z = y[0]
    closed_form = z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi)
    assert abs(crps_from_quantiles(y, normal_quantiles(0, 1), QUANTILE_LEVELS)[0] - closed_form) < 0.01


def test_cdf_interpolates_and_is_zero_or_one_outside():
    quantiles = normal_quantiles(0, 1, rows=3)
    value = np.array([0.0, -50.0, 50.0])
    assert np.allclose(cdf_at(value, quantiles, QUANTILE_LEVELS), [0.5, 0.0, 1.0], atol=1e-3)


def test_pit_is_uniform_for_a_calibrated_forecast():
    generator = np.random.default_rng(1)
    obs = generator.normal(size=4000)
    pit = pit_values(obs, normal_quantiles(0, 1, rows=4000), QUANTILE_LEVELS)
    counts = np.histogram(pit, bins=10, range=(0, 1))[0]
    assert counts.min() > 330 and counts.max() < 470


def test_ranked_probability_score_is_zero_for_a_perfect_forecast_and_counts_missed_categories():
    thresholds = [10.0, 20.0, 30.0]
    perfect = np.array([[0.0, 0.0, 0.0]])          # P(Y < threshold) when the flow is above every threshold
    assert ranked_probability_score(perfect, np.array([35.0]), thresholds)[0] == 0
    certain_low = np.array([[1.0, 1.0, 1.0]])      # forecast certain below all thresholds, flow above all of them
    assert ranked_probability_score(certain_low, np.array([35.0]), thresholds)[0] == 3


def test_block_bootstrap_interval_contains_the_estimate():
    generator = np.random.default_rng(0)
    days = np.repeat(np.arange(200), 3)
    covered = (generator.uniform(size=600) < 0.8).astype(float)
    estimate, low, high = block_bootstrap_ratio(days, covered, np.ones(600))
    assert low <= estimate <= high
