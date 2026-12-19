"""E5: forecasting when whole gauges go dark (plan E5).

An outage hides every feature that comes from the dark nodes. Three ways to cope are compared:
- plain ridge: missing features become the training mean (a silent "fill with average");
- node-dropout ridge: trained on copies of the training rows in which random upstream nodes are hidden, with a
  "was missing" flag per feature, so the model learns how to lean on the nodes that remain;
- fill-first ridge: the hidden features are first estimated from the features that remain (a ridge regression fitted
  on the training rows), then the plain ridge forecasts.
"""

import numpy as np
import pandas as pd

from app.forecast.baselines import Ridge, Standardiser, model_columns


def columns_of_nodes(table: pd.DataFrame, nodes: list[str]) -> list[str]:
    return [column for column in table.columns if any(column.startswith(f"{node}_") for node in nodes)]


def hide_nodes(table: pd.DataFrame, nodes: list[str]) -> pd.DataFrame:
    hidden = table.copy()
    hidden[columns_of_nodes(table, nodes)] = np.nan
    return hidden


class NodeDropoutRidge:
    """Ridge fitted on the rows plus copies with random upstream nodes hidden (missing flags added by Standardiser)."""
    name = "ridge_node_dropout"

    def __init__(self, alpha: float, upstream_nodes: list[str], copies: int = 3, probability: float = 0.4, seed: int = 0):
        self.alpha, self.upstream_nodes, self.copies = alpha, upstream_nodes, copies
        self.probability, self.seed = probability, seed

    def fit(self, table, lead):
        generator = np.random.default_rng(self.seed)
        parts = [table]
        for _ in range(self.copies):
            chosen = [node for node in self.upstream_nodes if generator.random() < self.probability]
            parts.append(hide_nodes(table, chosen))
        # the flag columns must exist for every upstream block, so hide each node once in a small extra copy
        for node in self.upstream_nodes:
            parts.append(hide_nodes(table, [node]).iloc[::7])
        self.model = Ridge(self.alpha).fit(pd.concat(parts), lead)
        return self

    def predict_cfs(self, table, lead):
        return self.model.predict_cfs(table, lead)


class FillFirstRidge:
    """Estimate the hidden nodes' features from the others, then use the plain ridge."""
    name = "ridge_fill_first"

    def __init__(self, alpha: float, regression_alpha: float = 10.0, make_model=Ridge):
        self.alpha, self.regression_alpha, self.make_model = alpha, regression_alpha, make_model

    def fit(self, table, lead):
        self.train = table.dropna(subset=[f"obs_h{lead}_cfs"])
        self.model = self.make_model(self.alpha).fit(self.train, lead)
        return self

    def predict_hidden(self, table: pd.DataFrame, lead: int, hidden_nodes: list[str]) -> np.ndarray:
        """Forecast for `table` rows whose features from `hidden_nodes` are unknown."""
        hidden_columns = columns_of_nodes(table, hidden_nodes)
        visible = [c for c in model_columns(table) if c not in hidden_columns]
        scaler = Standardiser().fit(self.train[visible])
        features = scaler.transform(self.train[visible])
        penalty = self.regression_alpha * np.eye(features.shape[1])
        targets = self.train[hidden_columns].fillna(self.train[hidden_columns].mean())
        centre = targets.mean().to_numpy()
        weights = np.linalg.solve(features.T @ features + penalty, features.T @ (targets.to_numpy() - centre))
        filled = table.copy()
        filled[hidden_columns] = scaler.transform(table[visible]) @ weights + centre
        return self.model.predict_cfs(filled, lead)
