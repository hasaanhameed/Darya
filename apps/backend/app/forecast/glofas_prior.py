"""S3: a ridge pulled toward weights learned on the GloFAS reanalysis before the gauge record starts (docs/PLAN_ROUND4.md).

The GloFAS table has the same columns as the gauge table (own lags, measured-upstream lags, day of year), so its ridge
weights can be carried over by column name. Dam columns have no GloFAS equivalent and keep prior weight 0.
The prior uses only 2015 to 2021, before any gauge year, so it carries no test information.
"""

import numpy as np
import pandas as pd

from app.forecast.baselines import Standardiser, model_columns
from app.forecast.tabular import delta_to_cfs, log_flow, target_delta
from app.forecast.targets import Target, measured_ancestors

CFS_PER_M3S = 35.3147                  # unit conversion at the model input
PRIOR_FIRST_DAY, PRIOR_LAST_DAY = "2015-01-01", "2021-12-31"
VALIDATION_YEAR = 2021
DAY_OF_YEAR_COLUMNS = ["doy_sin", "doy_cos"]


def glofas_world_table(discharge_m3s: pd.DataFrame, target: Target, leads: tuple[int, ...]) -> pd.DataFrame:
    """Gauge-style inputs and targets built from the GloFAS reanalysis, for the pre-gauge years."""
    flow = discharge_m3s.loc[PRIOR_FIRST_DAY:PRIOR_LAST_DAY] * CFS_PER_M3S
    node = target.node_id
    columns = {f"own_lag{k}": log_flow(flow[node].shift(k)) for k in (1, 2, 3)}
    for upstream in measured_ancestors(node):
        for k in (1, 2, 3):
            columns[f"{upstream}_outflow_lag{k}"] = log_flow(flow[upstream].shift(k))
    day_of_year = flow.index.dayofyear.to_numpy()
    columns["doy_sin"] = pd.Series(np.sin(2 * np.pi * day_of_year / 365.25), index=flow.index)
    columns["doy_cos"] = pd.Series(np.cos(2 * np.pi * day_of_year / 365.25), index=flow.index)
    table = pd.DataFrame(columns)
    table["base_cfs"] = flow[node].shift(1)
    for lead in leads:
        table[f"obs_h{lead}_cfs"] = flow[node].shift(-(lead - 1))
    return table.dropna(subset=["base_cfs"])


def ridge_weights_raw_units(table: pd.DataFrame, lead: int, alpha: float) -> pd.Series:
    """Ridge on the change from the last known value; weights per unit of each raw input column."""
    rows = table[table[f"obs_h{lead}_cfs"].notna()].dropna()
    scaler = Standardiser().fit(rows[model_columns(rows)])
    features = scaler.transform(rows[model_columns(rows)])
    delta = target_delta(rows, lead).to_numpy()
    standardised = np.linalg.solve(features.T @ features + alpha * np.eye(features.shape[1]), features.T @ (delta - delta.mean()))
    return pd.Series(standardised[:len(scaler.columns)] / scaler.std.to_numpy(), index=scaler.columns)


def fit_prior(table: pd.DataFrame, lead: int, alpha_grid: list[float]) -> pd.Series:
    """Prior weights: penalty chosen on the validation year (fitted on earlier years), then refitted on all pre-gauge years."""
    earlier = table[table.index.year < VALIDATION_YEAR]
    check = table[(table.index.year == VALIDATION_YEAR) & table[f"obs_h{lead}_cfs"].notna()].dropna()
    best, best_error = alpha_grid[0], np.inf
    for alpha in alpha_grid:
        weights = ridge_weights_raw_units(earlier, lead, alpha)
        intercept = target_delta(earlier.dropna(subset=[f"obs_h{lead}_cfs"]), lead).mean()
        error = np.sum((target_delta(check, lead).to_numpy() - intercept - check[weights.index].to_numpy() @ weights.to_numpy()) ** 2)
        if error < best_error:
            best, best_error = alpha, error
    return ridge_weights_raw_units(table, lead, best)


class PriorRidge:
    """Ridge whose penalty pulls the weights toward `prior` (raw-unit weights by column name) instead of toward 0."""
    name = "ridge_glofas_prior"

    def __init__(self, alpha: float, prior: pd.Series):
        self.alpha, self.prior = alpha, prior

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        features = self.scaler.transform(rows[model_columns(rows)])
        delta = target_delta(rows, lead).to_numpy()
        self.intercept = delta.mean()
        centre = np.zeros(features.shape[1])
        centre[:len(self.scaler.columns)] = self.prior.reindex(self.scaler.columns).fillna(0.0).to_numpy() * self.scaler.std.to_numpy()
        self.weights = np.linalg.solve(features.T @ features + self.alpha * np.eye(features.shape[1]),
                                       features.T @ (delta - self.intercept) + self.alpha * centre)
        return self

    def predict_cfs(self, table, lead):
        return delta_to_cfs(table, self.intercept + self.scaler.transform(table[self.scaler.columns]) @ self.weights)
