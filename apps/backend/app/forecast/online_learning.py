"""R1: refit the ridge during the test year on everything known at the issue time (docs/PLAN_ROUND6.md).

A training row (issue day d, lead h) is known on issue day T once its target day d + h - 1 is before T.
The ridge penalty is the one chosen for the yearly forward fit, so only the training rows change.
"""

import numpy as np
import pandas as pd

from app.forecast.baselines import Standardiser, model_columns
from app.forecast.evaluation import ModelSpec, usable_rows
from app.forecast.forward_evaluation import forward_choose_parameter
from app.forecast.tabular import delta_to_cfs, target_delta

REFIT_EVERY_DAYS = 7


class WeightedRidge:
    """The E1 ridge with a weight per training row (weights 1 give the plain ridge)."""

    def __init__(self, alpha: float, weights: np.ndarray | None = None):
        self.alpha, self.row_weights = alpha, weights

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        weights = np.ones(len(rows)) if self.row_weights is None else self.row_weights
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        features = self.scaler.transform(rows[model_columns(rows)])
        delta = target_delta(rows, lead).to_numpy()
        self.intercept = np.average(delta, weights=weights)
        weighted = features * weights[:, None]
        self.weights = np.linalg.solve(features.T @ weighted + self.alpha * np.eye(features.shape[1]),
                                       weighted.T @ (delta - self.intercept))
        return self

    def predict_cfs(self, table, lead):
        return delta_to_cfs(table, self.intercept + self.scaler.transform(table[self.scaler.columns]) @ self.weights)


def known_rows(table: pd.DataFrame, lead: int, issue_day: pd.Timestamp) -> pd.DataFrame:
    """Rows whose target day is before `issue_day`, so their observed value is known on that day."""
    rows = table[table[f"obs_h{lead}_cfs"].notna()]
    return rows[rows.index + pd.Timedelta(days=lead - 1) < issue_day]


def online_frame(table: pd.DataFrame, series: str, test_year: int, lead: int, alpha_grid: list[float],
                 half_life_days: float | None = None, shuffle_current_year: bool = False, seed: int = 0) -> pd.DataFrame:
    """Forecasts for one series, test year and lead, refitting every REFIT_EVERY_DAYS on the rows known by then."""
    spec = ModelSpec("ridge", lambda a: WeightedRidge(a), alpha_grid)
    alpha = forward_choose_parameter(spec, table, lead, test_year)
    test_rows = usable_rows(table, lead, table.index[table.index.year == test_year])
    rng = np.random.default_rng(seed)
    parts = []
    for start in pd.date_range(f"{test_year}-01-01", f"{test_year}-12-31", freq=f"{REFIT_EVERY_DAYS}D"):
        chunk = test_rows[(test_rows.index >= start) & (test_rows.index < start + pd.Timedelta(days=REFIT_EVERY_DAYS))]
        if chunk.empty:
            continue
        train = known_rows(table, lead, start)
        if shuffle_current_year:
            train = train.copy()
            current = train.index.year == test_year
            train.loc[current, f"obs_h{lead}_cfs"] = rng.permutation(train.loc[current, f"obs_h{lead}_cfs"].to_numpy())
        weights = None
        if half_life_days is not None:
            age_days = (start - train.index).days.to_numpy()
            weights = 0.5 ** (age_days / half_life_days)
        model = WeightedRidge(alpha, weights).fit(train, lead)
        parts.append(pd.DataFrame({
            "date": chunk.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead, "fold_year": test_year,
            "train_rows": len(train), "obs": chunk[f"obs_h{lead}_cfs"].to_numpy(),
            "pred": model.predict_cfs(chunk, lead), "base": chunk["base_cfs"].to_numpy()}))
    return pd.concat(parts, ignore_index=True)
