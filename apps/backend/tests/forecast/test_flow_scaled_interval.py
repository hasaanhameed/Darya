import numpy as np
import pandas as pd

from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.flow_scaled_interval import (flow_level, fit_multiplier, multiplier, normalised_residual,
                                                with_flow_scaled_intervals, with_regime_conformal)
from app.forecast.probabilistic_forecast import ProbForecast
from scipy import stats


def noisy_forecast(seed: int = 0) -> ProbForecast:
    """Forecasts for 2022 to 2024 whose true spread grows with the flow, but whose intervals have the same width at every flow."""
    rng = np.random.default_rng(seed)
    days = pd.date_range("2022-01-01", "2024-12-31")
    base = np.exp(rng.uniform(np.log(1000), np.log(100000), len(days)))
    spread = 0.02 + 0.2 * (np.log(base) - np.log(1000)) / np.log(100)       # in log units, larger at high flow
    obs = np.expm1(np.log1p(base) + rng.normal(0, 1, len(days)) * spread)
    meta = pd.DataFrame({"date": days, "issue_date": days, "series": "jinnah_outflow", "lead": 1,
                         "fold_year": days.year, "obs": obs, "base": base})
    fixed_spread = 0.1
    quantiles = np.expm1(np.log1p(base)[:, None] + fixed_spread * stats.norm.ppf(QUANTILE_LEVELS)[None, :])
    return ProbForecast("toy", -1, meta, quantiles)


def covered(forecast: ProbForecast, mask: np.ndarray, nominal: float = 0.8) -> float:
    low, high = forecast.intervals[nominal]
    obs = forecast.meta["obs"].to_numpy()
    return float(((obs >= low) & (obs <= high))[mask].mean())


def test_a_wide_residual_gets_a_large_normalised_value_and_an_inside_one_a_small_value():
    r = normalised_residual(np.array([0.0, 3.0, 0.5]), np.array([0.0, 0.0, 0.0]), np.array([-1.0, -1.0, -1.0]), np.array([1.0, 1.0, 1.0]))
    assert r[0] == 0 and r[1] == 3 and r[2] == 0.5


def test_the_multiplier_grows_with_the_flow_when_the_spread_grows_with_the_flow():
    forecast = noisy_forecast()
    base = forecast.meta["base"].to_numpy()
    median = np.log1p(forecast.quantiles[:, 10])
    low, high = (np.log1p(bound) for bound in forecast.intervals[0.8])
    r = normalised_residual(np.log1p(forecast.meta["obs"].to_numpy()), median, low, high)
    z = flow_level(base, base)
    intercept, slope = fit_multiplier(z, r, 0.8)
    assert slope > 0.5 and multiplier(np.array([2.0]), intercept, slope)[0] > multiplier(np.array([-2.0]), intercept, slope)[0]


def test_flow_scaled_intervals_cover_high_flows_better_than_the_fixed_width():
    forecast = noisy_forecast()
    scaled = with_flow_scaled_intervals(forecast, "scaled", forward=False)
    test_year = (forecast.meta["fold_year"] == 2023).to_numpy()
    high = test_year & (forecast.meta["base"].to_numpy() > 30000)
    assert covered(scaled, high) > covered(forecast, high) + 0.15
    assert abs(covered(scaled, high) - 0.8) < 0.1


def test_forward_scaling_leaves_the_first_year_unchanged_because_it_has_no_earlier_years():
    forecast = noisy_forecast()
    scaled = with_flow_scaled_intervals(forecast, "scaled", forward=True)
    first_year = (forecast.meta["fold_year"] == 2022).to_numpy()
    assert np.allclose(scaled.intervals[0.8][0][first_year], forecast.intervals[0.8][0][first_year])


def test_regime_conformal_returns_a_finite_interval_for_every_row():
    forecast = noisy_forecast()
    result = with_regime_conformal(forecast, "regime")
    low, high = result.intervals[0.8]
    assert np.isfinite(low).all() and (high >= low).all()
