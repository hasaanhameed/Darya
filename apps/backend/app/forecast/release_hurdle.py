"""N4: forecasting the dam release as a hurdle model.

A dam release mostly stays where it is, and now and then it moves. One regression for all days blends the two cases.
A hurdle model splits them:
1. will the release move by more than `threshold` (on the log1p scale, about 10% for 0.10) by the target day?
2. if it moves, by how much and in which direction? (fitted on the days that moved only)

The forecast is either the expected change (probability times the size) or a hard rule: hold the last release unless the
probability of a move is above 0.5. "Hold the last release" is the persistence forecast and the model to beat (E8).
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from app.forecast import folds
from app.forecast.baselines import Standardiser, model_columns
from app.forecast.evaluation import ModelSpec, choose_parameter, usable_rows
from app.forecast.forward_evaluation import earlier_dates, forward_choose_parameter
from app.forecast.tabular import LEADS, delta_to_cfs, log_flow, target_delta

CHANGE_THRESHOLD = 0.10           # on log1p(flow); about a 10% move of the release
MIN_CHANGED_ROWS = 20             # below this the size model is just the mean of the moves


class Hurdle:
    """Two-stage release forecast. `alpha` is the L2 penalty of both stages (logistic C = 1 / alpha)."""

    def __init__(self, alpha: float, threshold: float = CHANGE_THRESHOLD, mode: str = "expected"):
        if mode not in ("expected", "hard"):
            raise ValueError(f"Unknown mode {mode}")
        self.alpha, self.threshold, self.mode = alpha, threshold, mode
        self.name = f"hurdle_{mode}"

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        features = self.scaler.transform(rows[model_columns(rows)])
        delta = target_delta(rows, lead).to_numpy()
        moved = np.abs(delta) > self.threshold
        self.base_rate = float(moved.mean())
        self.classifier = None
        if moved.any() and not moved.all():
            self.classifier = LogisticRegression(C=1.0 / self.alpha, max_iter=500).fit(features, moved)
        self.size_intercept, self.size_weights = self._fit_size(features[moved], delta[moved])
        return self

    def _fit_size(self, features, delta):
        """Ridge on the moved days; with too few of them, only their mean (no weights)."""
        if len(delta) < MIN_CHANGED_ROWS:
            return (float(delta.mean()) if len(delta) else 0.0), np.zeros(features.shape[1])
        intercept = delta.mean()
        penalty = self.alpha * np.eye(features.shape[1])
        weights = np.linalg.solve(features.T @ features + penalty, features.T @ (delta - intercept))
        return float(intercept), weights

    def change_probability(self, table, lead):
        features = self.scaler.transform(table[self.scaler.columns])
        if self.classifier is None:
            return np.full(len(table), self.base_rate)
        return self.classifier.predict_proba(features)[:, 1]

    def predict_delta(self, table, lead):
        features = self.scaler.transform(table[self.scaler.columns])
        size = self.size_intercept + features @ self.size_weights
        probability = self.change_probability(table, lead)
        if self.mode == "expected":
            return probability * size
        return np.where(probability > 0.5, size, 0.0)

    def predict_cfs(self, table, lead):
        return delta_to_cfs(table, self.predict_delta(table, lead))


def momentum(table: pd.DataFrame) -> np.ndarray:
    """Size of the last known daily change, on the log1p scale: the simplest signal that a release is on the move."""
    return np.abs(log_flow(table["base_cfs"]) - log_flow(table["prev_cfs"])).fillna(0).to_numpy()


def hurdle_frame(tables: dict[str, pd.DataFrame], test_years: list[int], alpha_grid: list[float], forward: bool,
                 threshold: float = CHANGE_THRESHOLD, leads=LEADS) -> pd.DataFrame:
    """Forecasts of both hurdle modes, plus what the change event needs: probability, event, base rate and momentum.

    `forward=True` fits on earlier years only (N3); otherwise on every other year with a purge (ADR-033).
    """
    spec = ModelSpec("hurdle_expected", lambda a: Hurdle(a, threshold, "expected"), alpha_grid)
    parts = []
    for series, table in tables.items():
        for test_year in test_years:
            train_days = (earlier_dates(table.index, test_year) if forward
                          else folds.train_dates(table.index, [test_year]))
            test_days = table.index[table.index.year == test_year]
            for lead in leads:
                train_rows = usable_rows(table, lead, train_days)
                test_rows = usable_rows(table, lead, test_days)
                if len(train_rows) < 60 or len(test_rows) < 10:
                    continue
                chooser = forward_choose_parameter if forward else choose_parameter
                alpha = chooser(spec, table, lead, test_year)
                fitted = Hurdle(alpha, threshold).fit(train_rows, lead)
                observed = test_rows[f"obs_h{lead}_cfs"].to_numpy()
                event = np.abs(log_flow(observed) - log_flow(test_rows["base_cfs"].to_numpy())) > threshold
                for mode in ("expected", "hard"):
                    fitted.mode = mode
                    parts.append(pd.DataFrame({
                        "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                        "fold_year": test_year, "model": f"hurdle_{mode}", "alpha": alpha,
                        "obs": observed, "pred": fitted.predict_cfs(test_rows, lead), "base": test_rows["base_cfs"].to_numpy(),
                        "probability": fitted.change_probability(test_rows, lead), "event": event,
                        "base_rate": fitted.base_rate, "momentum": momentum(test_rows)}))
    return pd.concat(parts, ignore_index=True)
