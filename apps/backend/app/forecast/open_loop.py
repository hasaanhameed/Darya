"""The open-loop twin of E7: a model that gets no recent observation of any measured flow or level.

It reads only rainfall, GloFAS (as available at the issue time), the season, and (through the choice of
inputs) the node's place in the river network. So it must predict the *absolute* log flow of the target
day, not a change from the last known value. It is the digital twin running without assimilation.

Rows are issue days T. Every input is read through `AsOfView.lagged`. The observed flows in the table
(`obs_h<lead>_cfs`, `base_cfs`) are only used as training targets and for scoring, never as inputs: the
feature columns are the ones whose names do not end in `_cfs` (the same rule as baselines.model_columns).
"""

import numpy as np
import pandas as pd

from app.forecast.baselines import Standardiser, model_columns
from app.forecast.panel import AsOfView, target_day_values
from app.forecast.tabular import log_flow
from app.forecast.targets import Target, ancestors

RAIN_WINDOWS = ((2, 4), (5, 14), (15, 30))      # lags (days before the issue day), inclusive
GLOFAS_LAGS = (5, 6)                             # GloFAS is known from lag 5 (data_availability.csv)
SEASON_HARMONICS = (1, 2, 3)


def open_loop_features(views: dict[str, AsOfView], target: Target) -> pd.DataFrame:
    """Rainfall, GloFAS and season for the node and everything upstream of it. No flow or level of any gauge."""
    columns: dict[str, pd.Series] = {}
    nodes = [target.node_id, *ancestors(target.node_id)]
    rain, glofas = views["catchment_rainfall_mm"], views["discharge_m3s"]
    for node in nodes:
        for k in GLOFAS_LAGS:
            columns[f"{node}_glofas_lag{k}"] = log_flow(glofas.lagged(k)[node])
        for first, last in RAIN_WINDOWS:
            total = sum(rain.lagged(k)[node] for k in range(first, last + 1))
            columns[f"{node}_rain_sum_lag{first}to{last}"] = np.log1p(total)
    days = views[target.variable].filled.index
    day_of_year = days.dayofyear.to_numpy()
    for harmonic in SEASON_HARMONICS:
        angle = 2 * np.pi * harmonic * day_of_year / 365.25
        columns[f"doy_sin{harmonic}"] = pd.Series(np.sin(angle), index=days)
        columns[f"doy_cos{harmonic}"] = pd.Series(np.cos(angle), index=days)
    return pd.DataFrame(columns)


def build_open_loop_table(views: dict[str, AsOfView], target: Target, leads) -> pd.DataFrame:
    """Open-loop features plus `base_cfs` (persistence) and `obs_h<lead>_cfs`, for scoring and training targets."""
    table = open_loop_features(views, target)
    values = views[target.variable]
    table["base_cfs"] = values.lagged(1)[target.node_id]
    for lead in leads:
        table[f"obs_h{lead}_cfs"] = target_day_values(values.observed, lead)[target.node_id]
    return table


class OpenLoopRidge:
    """Ridge regression of the absolute log1p flow of the target day on the open-loop features."""
    name = "open_loop"

    def __init__(self, alpha: float = 100.0):
        self.alpha = alpha

    def fit(self, table: pd.DataFrame, lead: int) -> "OpenLoopRidge":
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        features = self.scaler.transform(rows[model_columns(rows)])
        target = log_flow(rows[f"obs_h{lead}_cfs"]).to_numpy()
        self.intercept = target.mean()
        penalty = self.alpha * np.eye(features.shape[1])
        self.weights = np.linalg.solve(features.T @ features + penalty, features.T @ (target - self.intercept))
        return self

    def predict_log(self, table: pd.DataFrame) -> pd.Series:
        """Predicted log1p flow of the target day, one value per issue day (row)."""
        features = self.scaler.transform(table[self.scaler.columns])
        return pd.Series(self.intercept + features @ self.weights, index=table.index)

    def predict_cfs(self, table: pd.DataFrame, lead: int) -> np.ndarray:
        return np.maximum(np.expm1(self.predict_log(table).to_numpy()), 0)


def by_target_day(prediction_by_issue_day: pd.Series, lead: int) -> pd.Series:
    """Re-index a prediction made on issue day T so that it sits on the day it is a prediction for (T + lead - 1)."""
    return pd.Series(prediction_by_issue_day.to_numpy(),
                     index=prediction_by_issue_day.index + pd.Timedelta(days=lead - 1))
