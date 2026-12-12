"""Quantile regression baseline for E6: LightGBM with the quantile objective on the E1 features (tabular.build_table).

It is fitted per target series, lead and quantile level, learning the log change from the last known flow
like the other E1 models. The calibration year of the frozen split-conformal setup is kept out of the fit.
"""

import numpy as np
import pandas as pd

from app.forecast import folds
from app.forecast.baselines import model_columns
from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.tabular import target_delta

FITTED_LEVELS = np.array([0.01, 0.025, 0.05, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 0.95, 0.975, 0.99])


def nearest_calibration_year(test_year: int, available_years: list[int]) -> int:
    """The other year closest to the test year (the earlier one when two are equally close)."""
    return min((year for year in available_years if year != test_year), key=lambda year: (abs(year - test_year), year))


def calibration_block(year: int, purge_days: int = folds.PURGE_DAYS) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The monsoon of `year` plus the purge gap on both sides: kept out of the fit so the calibration scores are honest."""
    return (pd.Timestamp(year, 7, 1) - pd.Timedelta(days=purge_days), pd.Timestamp(year, 9, 30) + pd.Timedelta(days=purge_days))


class QuantileGradientBoosting:
    name = "quantile_regression"

    def __init__(self, leaves: int = 4, trees: int = 150, seed: int = 0):
        self.leaves, self.trees, self.seed = leaves, trees, seed

    def fit(self, table: pd.DataFrame, lead: int):
        import lightgbm

        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.columns = model_columns(rows)
        delta = target_delta(rows, lead)
        self.models = [lightgbm.LGBMRegressor(
            objective="quantile", alpha=float(level), n_estimators=self.trees, learning_rate=0.05, num_leaves=self.leaves,
            min_child_samples=15, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
            random_state=self.seed, n_jobs=1, verbose=-1).fit(rows[self.columns], delta) for level in FITTED_LEVELS]
        return self

    def predict_delta_quantiles(self, table: pd.DataFrame) -> np.ndarray:
        """Log-change quantiles at QUANTILE_LEVELS, [rows, levels]: sorted, linear between fitted levels, flat beyond the outer ones."""
        fitted = np.sort(np.stack([model.predict(table[self.columns]) for model in self.models], axis=1), axis=1)
        return np.stack([np.interp(QUANTILE_LEVELS, FITTED_LEVELS, row) for row in fitted])
