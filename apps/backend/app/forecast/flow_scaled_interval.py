"""N5: prediction intervals whose width depends on the flow level (heteroscedastic uncertainty).

E6 found that the CMAL intervals cover too few days when flows are high. Two ways to react, both applied to the stored
CMAL quantiles (no new network training):

1. A flow-level multiplier. On other years' forecasts, every observation gets a normalised residual r: its distance from the
   median divided by the distance from the median to the interval edge on that side. If the interval were right, r would be
   at most 1 on `nominal` of the days. A linear quantile regression of r on the flow level z at the `nominal` level says by
   how much the interval must grow or shrink at each flow level. z is the log1p of the last known flow at issue time, so the
   multiplier uses only what is known when the forecast is issued.
2. A regime split of adaptive conformal inference: separate ACI states for days with a high and a normal last known flow.

Everything works on log1p(flow), like conformal.py.
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import QuantileRegressor

from app.forecast import conformal, folds
from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.forward_evaluation import earlier_dates
from app.forecast.probabilistic_forecast import NOMINAL_LEVELS, ProbForecast, group_positions

MULTIPLIER_RANGE = (0.5, 5.0)
MIN_TRAINING_ROWS = 60
HIGH_FLOW_PERCENTILE = 80          # a "high" last known flow is above this percentile of the training years
MEDIAN_INDEX = int(np.argmin(np.abs(QUANTILE_LEVELS - 0.5)))


def flow_level(base_cfs: np.ndarray, reference_base_cfs: np.ndarray) -> np.ndarray:
    """Standardised log1p of the last known flow, using the mean and spread of the training years' last known flows."""
    reference = np.log1p(reference_base_cfs)
    spread = reference.std() if reference.std() > 0 else 1.0
    return (np.log1p(base_cfs) - reference.mean()) / spread


def normalised_residual(y: np.ndarray, median: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    """|y - median| divided by the median-to-edge distance on the side where y fell. At most 1 means inside the interval."""
    below_distance = np.maximum(median - lower, 1e-6)
    above_distance = np.maximum(upper - median, 1e-6)
    return np.where(y >= median, (y - median) / above_distance, (median - y) / below_distance)


def fit_multiplier(z: np.ndarray, residual: np.ndarray, nominal: float) -> tuple[float, float]:
    """(intercept, slope) of the `nominal` quantile of the normalised residual as a straight line in z."""
    model = QuantileRegressor(quantile=nominal, alpha=0.0, solver="highs").fit(z[:, None], residual)
    return float(model.intercept_), float(model.coef_[0])


def multiplier(z: np.ndarray, intercept: float, slope: float) -> np.ndarray:
    return np.clip(intercept + slope * z, *MULTIPLIER_RANGE)


def training_rows(meta: pd.DataFrame, positions: np.ndarray, test_year: int, forward: bool) -> np.ndarray:
    """Positions of the same series and lead in other years: all other years (30-day purge), or earlier years only."""
    issue = pd.DatetimeIndex(meta["issue_date"])
    allowed = (earlier_dates(issue, test_year) if forward else folds.train_dates(issue, [test_year]))
    return np.flatnonzero(issue.isin(allowed) & (meta["series"] == meta["series"].iloc[positions[0]]).to_numpy()
                          & (meta["lead"] == meta["lead"].iloc[positions[0]]).to_numpy())


def with_flow_scaled_intervals(forecast: ProbForecast, name: str, forward: bool) -> ProbForecast:
    """The same quantiles, with each interval stretched by a flow-level multiplier learned on other years.

    Where there are too few training rows, the interval is left as it was. With `forward=True` only fold years that have
    earlier training years are changed."""
    meta = forecast.meta
    median = np.log1p(forecast.quantiles[:, MEDIAN_INDEX])
    base = meta["base"].to_numpy()
    y = np.log1p(meta["obs"].to_numpy())
    intervals = {n: (low.copy(), high.copy()) for n, (low, high) in forecast.intervals.items()}
    coefficients = []
    for (year, series, lead), positions in group_positions(meta):
        train = training_rows(meta, positions, year, forward)
        if len(train) < MIN_TRAINING_ROWS:
            continue
        z_train = flow_level(base[train], base[train])
        z_test = flow_level(base[positions], base[train])
        for nominal in NOMINAL_LEVELS:
            low_log, high_log = (np.log1p(bound) for bound in forecast.intervals[nominal])
            residual = normalised_residual(y[train], median[train], low_log[train], high_log[train])
            intercept, slope = fit_multiplier(z_train, residual, nominal)
            factor = multiplier(z_test, intercept, slope)
            intervals[nominal][0][positions] = np.expm1(median[positions] - factor * (median[positions] - low_log[positions]))
            intervals[nominal][1][positions] = np.expm1(median[positions] + factor * (high_log[positions] - median[positions]))
            coefficients.append({"fold_year": year, "series": series, "lead": lead, "nominal": nominal,
                                 "intercept": intercept, "slope": slope, "training_rows": len(train)})
    scaled = forecast.renamed(name, {n: (np.clip(low, 0, None), np.clip(high, 0, None)) for n, (low, high) in intervals.items()})
    scaled.coefficients = pd.DataFrame(coefficients)
    return scaled


def with_regime_conformal(forecast: ProbForecast, name: str, forward: bool = False) -> ProbForecast:
    """AgACI with a separate state for days whose last known flow is high and for the other days (a Mondrian split).

    The high regime starts empty each year, so it widens only after it has seen 10 known scores."""
    meta = forecast.meta
    base = meta["base"].to_numpy()
    intervals = {n: (np.zeros(len(meta)), np.zeros(len(meta))) for n in NOMINAL_LEVELS}
    for (year, series, lead), positions in group_positions(meta):
        train = training_rows(meta, positions, year, forward)
        limit = np.percentile(base[train], HIGH_FLOW_PERCENTILE) if len(train) else np.inf
        for regime in (base[positions] >= limit, base[positions] < limit):
            chosen = positions[regime]
            if len(chosen) == 0:
                continue
            for nominal in NOMINAL_LEVELS:
                low_log, high_log = (np.log1p(bound) for bound in forecast.intervals[nominal])
                run = conformal.run_adaptive_conformal(
                    meta["issue_date"].to_numpy()[chosen], meta["date"].to_numpy()[chosen],
                    np.log1p(meta["obs"].to_numpy()[chosen]), low_log[chosen], high_log[chosen], 1 - nominal)
                intervals[nominal][0][chosen], intervals[nominal][1][chosen] = (np.expm1(bound) for bound in run["agaci"])
    return forecast.renamed(name, {n: (np.clip(low, 0, None), np.clip(high, 0, None)) for n, (low, high) in intervals.items()})
