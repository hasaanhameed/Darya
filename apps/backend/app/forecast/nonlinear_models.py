"""R5: two nonlinear models that need little data (docs/PLAN_ROUND6.md). Both learn the log change from the last known flow."""

import numpy as np
from sklearn.kernel_ridge import KernelRidge
from sklearn.neighbors import NearestNeighbors

from app.forecast.baselines import Standardiser, model_columns
from app.forecast.tabular import delta_to_cfs, target_delta


class RbfKernelRidge:
    """Kernel ridge with an RBF kernel on the standardised inputs; `parameter` is (penalty, kernel width gamma)."""

    def __init__(self, parameter: tuple[float, float]):
        self.alpha, self.gamma = parameter

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        delta = target_delta(rows, lead).to_numpy()
        self.intercept = delta.mean()
        self.model = KernelRidge(alpha=self.alpha, kernel="rbf", gamma=self.gamma).fit(self.scaler.transform(rows), delta - self.intercept)
        return self

    def predict_cfs(self, table, lead):
        return delta_to_cfs(table, self.intercept + self.model.predict(self.scaler.transform(table)))


class Analogues:
    """The mean log change of the `neighbours` training days closest in standardised input space."""

    def __init__(self, neighbours: int = 10):
        self.neighbours = neighbours

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        self.changes = target_delta(rows, lead).to_numpy()
        self.index = NearestNeighbors(n_neighbors=self.neighbours).fit(self.scaler.transform(rows))
        return self

    def predict_cfs(self, table, lead):
        _, nearest = self.index.kneighbors(self.scaler.transform(table))
        return delta_to_cfs(table, self.changes[nearest].mean(axis=1))
