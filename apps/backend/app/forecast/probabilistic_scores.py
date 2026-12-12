"""Scores of probabilistic forecasts for E6 (plan 2.5), computed from quantiles of the predictive distribution.

A forecast is a table of quantiles, one row per forecast and one column per level in `levels`, in cfs and
sorted from low to high. Nothing here fits anything.
"""

import numpy as np


def sort_quantiles(quantiles: np.ndarray) -> np.ndarray:
    """Remove quantile crossing by sorting each row."""
    return np.sort(quantiles, axis=1)


def pinball_loss(obs: np.ndarray, quantiles: np.ndarray, levels: np.ndarray) -> np.ndarray:
    """Pinball loss of every quantile, [n, L]."""
    error = obs[:, None] - quantiles
    return np.maximum(levels[None, :] * error, (levels[None, :] - 1) * error)


def crps_from_quantiles(obs: np.ndarray, quantiles: np.ndarray, levels: np.ndarray) -> np.ndarray:
    """CRPS per forecast: twice the area under the pinball loss over the levels (the outer 0.1% tails are dropped)."""
    return 2 * np.trapezoid(pinball_loss(obs, quantiles, levels), levels, axis=1)


def cdf_at(value: np.ndarray, quantiles: np.ndarray, levels: np.ndarray) -> np.ndarray:
    """P(Y < value) by linear interpolation between quantiles; 0 below the lowest and 1 above the highest quantile."""
    value = np.broadcast_to(np.asarray(value, dtype=float), (len(quantiles),))
    position = (quantiles < value[:, None]).sum(axis=1)          # quantiles strictly below the value
    inside = (position > 0) & (position < quantiles.shape[1])
    row = np.arange(len(quantiles))
    lower_index, upper_index = np.clip(position - 1, 0, None), np.clip(position, None, quantiles.shape[1] - 1)
    lower, upper = quantiles[row, lower_index], quantiles[row, upper_index]
    share = np.where(upper > lower, (value - lower) / np.where(upper > lower, upper - lower, 1), 0.5)
    interpolated = levels[lower_index] + share * (levels[upper_index] - levels[lower_index])
    return np.where(inside, interpolated, np.where(position == 0, 0.0, 1.0))


def pit_values(obs: np.ndarray, quantiles: np.ndarray, levels: np.ndarray, seed: int = 0) -> np.ndarray:
    """Probability integral transform F(obs). Outside the outer quantiles it is drawn uniformly in the 0.1% tail."""
    pit = cdf_at(obs, quantiles, levels)
    generator = np.random.default_rng(seed)
    tail = levels[0]
    pit = np.where(pit <= 0, generator.uniform(0, tail, len(pit)), pit)
    return np.where(pit >= 1, generator.uniform(1 - tail, 1, len(pit)), pit)


def interval_from_quantiles(quantiles: np.ndarray, levels: np.ndarray, nominal: float) -> tuple[np.ndarray, np.ndarray]:
    """Central interval of the given nominal coverage (0.8 or 0.95) taken at its two quantile levels."""
    low, high = (1 - nominal) / 2, 1 - (1 - nominal) / 2
    return (quantiles[:, int(np.argmin(np.abs(levels - low)))], quantiles[:, int(np.argmin(np.abs(levels - high)))])


def category_cdf_terms(quantiles: np.ndarray, levels: np.ndarray, thresholds_cfs: list[float]) -> np.ndarray:
    """P(Y < threshold) for each flood-category threshold, [n, number of thresholds]."""
    return np.stack([cdf_at(threshold, quantiles, levels) for threshold in thresholds_cfs], axis=1)


def ranked_probability_score(below_probability: np.ndarray, obs: np.ndarray, thresholds_cfs: list[float]) -> np.ndarray:
    """RPS over the categories (below Low, Low, ..., Exceptional): squared gaps between forecast and observed cumulative probabilities."""
    observed_below = (obs[:, None] < np.array(thresholds_cfs)[None, :]).astype(float)
    return ((below_probability - observed_below) ** 2).sum(axis=1)


def block_bootstrap_ratio(day_index: np.ndarray, counts: np.ndarray, totals: np.ndarray, block_days: int = 10,
                          resamples: int = 500, seed: int = 0) -> tuple[float, float, float]:
    """(estimate, low, high) 95% interval of sum(counts)/sum(totals), resampling blocks of calendar days.

    `day_index` is each row's day number; rows of the same day move together, and `block_days` consecutive
    days are drawn together so that neighbouring days (one flood) stay together.
    """
    estimate = counts.sum() / totals.sum() if totals.sum() else float("nan")
    first, last = day_index.min(), day_index.max()
    days = int(last - first + 1)
    per_day_counts = np.bincount((day_index - first).astype(int), weights=counts, minlength=days)
    per_day_totals = np.bincount((day_index - first).astype(int), weights=totals, minlength=days)
    if days < 2 * block_days or per_day_totals.sum() == 0:
        return float(estimate), float("nan"), float("nan")
    generator = np.random.default_rng(seed)
    block_count = int(np.ceil(days / block_days))
    starts = generator.integers(0, days - block_days + 1, size=(resamples, block_count))
    positions = (starts[:, :, None] + np.arange(block_days)[None, None, :]).reshape(resamples, -1)[:, :days]
    drawn_totals = per_day_totals[positions].sum(axis=1)
    ratios = np.where(drawn_totals > 0, per_day_counts[positions].sum(axis=1) / np.where(drawn_totals > 0, drawn_totals, 1), np.nan)
    low, high = np.nanpercentile(ratios, [2.5, 97.5])
    return float(estimate), float(low), float(high)
