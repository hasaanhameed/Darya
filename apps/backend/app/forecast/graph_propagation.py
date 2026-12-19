"""Graph residual propagation (E7, rung 4): pass upstream forecast errors down the river to a downstream node.

The open-loop twin's error at an upstream gauge on day d is seen at the downstream gauge about `travel lag`
days later. For the target day D = T + lead - 1 the upstream error of day D - lag is wanted, but only days up
to T-1 are known at the issue time, so the newest known residual is used when D - lag is later than that.

For each upstream node a travel lag (0..max) is chosen by least squares on training rows, and the gains
of all upstream nodes are then fitted together with a ridge penalty. The residuals come from
state_updating.residual_history, so nothing from day T or later is read.
"""

import numpy as np
import pandas as pd

TRAVEL_LAGS_DAYS = (0, 1, 2, 3, 4, 5)


def upstream_feature(history: pd.DataFrame, travel_lag_days: int, lead: int) -> pd.Series:
    """Upstream residual at day D - lag, or the newest known one (day T-1) when that day is not yet known."""
    days_back = max(1, travel_lag_days - lead + 1)
    return history[days_back]


def fit_slope(feature: pd.Series, residual_to_predict: pd.Series) -> float:
    """Sum of squared error removed by the best single gain (larger is better)."""
    usable = feature.notna() & residual_to_predict.notna()
    x, y = feature[usable].to_numpy(), residual_to_predict[usable].to_numpy()
    return float((x @ y) ** 2 / (x @ x)) if len(x) > 0 and x @ x > 0 else 0.0


class GraphResidualPropagation:
    """Correction of one downstream series at one lead from the residuals of its measured upstream nodes."""
    name = "graph_residual_propagation"

    def __init__(self, upstream_nodes: list[str], ridge_penalty: float = 0.01):
        self.upstream_nodes = upstream_nodes
        self.ridge_penalty = ridge_penalty

    def features(self, histories: dict[str, pd.DataFrame], lead: int) -> pd.DataFrame:
        columns = {node: upstream_feature(histories[node], self.travel_lags[node], lead) for node in self.upstream_nodes}
        return pd.DataFrame(columns).fillna(0.0)

    def fit(self, histories: dict[str, pd.DataFrame], lead: int, residual_to_predict: pd.Series) -> "GraphResidualPropagation":
        """`histories[node]` is state_updating.residual_history of the upstream node at the same lead."""
        self.travel_lags = {}
        for node in self.upstream_nodes:
            gains = [fit_slope(upstream_feature(histories[node], lag, lead), residual_to_predict)
                     for lag in TRAVEL_LAGS_DAYS]
            self.travel_lags[node] = TRAVEL_LAGS_DAYS[int(np.argmax(gains))]   # ties go to the shorter lag
        features = self.features(histories, lead)
        usable = residual_to_predict.notna()
        x, y = features[usable].to_numpy(), residual_to_predict[usable].to_numpy()
        scale = np.trace(x.T @ x) / x.shape[1]          # the penalty is relative to the size of the features
        solution = np.linalg.solve(x.T @ x + self.ridge_penalty * scale * np.eye(x.shape[1]), x.T @ y)
        self.gains = dict(zip(self.upstream_nodes, solution))
        return self

    def correction(self, histories: dict[str, pd.DataFrame], lead: int) -> pd.Series:
        features = self.features(histories, lead)
        return features @ pd.Series(self.gains)
