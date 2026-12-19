"""The simple forecasting models of E1. Each is fitted per target series and lead, on training rows only.

A model has `fit(table, lead)` and `predict_cfs(table, lead)`. `table` comes from tabular.build_table.
Models that learn a change from the last known value work on log1p(flow), see tabular.target_delta.
"""

import numpy as np
import pandas as pd

from app.forecast.tabular import delta_to_cfs, log_flow, target_delta

SEASON_WINDOW_DAYS = 7


class Persistence:
    """The flow stays at its last known value."""
    name = "persistence"

    def fit(self, table, lead):
        return self

    def predict_cfs(self, table, lead):
        return table["base_cfs"].to_numpy()


class DampedTrend:
    """The last daily change is carried forward, shrinking by `damping` each day (fitted on training rows)."""
    name = "persistence_trend"

    def __init__(self, damping: float | None = None):
        self.damping = damping

    def forecast(self, table, lead, damping):
        change = (table["base_cfs"] - table["prev_cfs"]).fillna(0).to_numpy()
        steps = sum(damping ** j for j in range(1, lead + 1))
        return np.maximum(table["base_cfs"].to_numpy() + change * steps, 0)

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        observed = rows[f"obs_h{lead}_cfs"].to_numpy()
        errors = {d: np.sum((observed - self.forecast(rows, lead, d)) ** 2) for d in (0.0, 0.25, 0.5, 0.75, 1.0)}
        self.damping = min(errors, key=errors.get)
        return self

    def predict_cfs(self, table, lead):
        return self.forecast(table, lead, self.damping)


class Climatology:
    """The training years' mean flow (on the log scale) around the same calendar day as the target day."""
    name = "climatology"

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        target_days = rows.index + pd.Timedelta(days=lead - 1)
        self.mean_by_day = pd.Series(log_flow(rows[f"obs_h{lead}_cfs"].to_numpy()), index=target_days.dayofyear)
        self.mean_by_day = self.mean_by_day.groupby(level=0).mean()
        return self

    def predict_cfs(self, table, lead):
        days = (table.index + pd.Timedelta(days=lead - 1)).dayofyear
        values = []
        for day in days:
            near = [(day + offset - 1) % 366 + 1 for offset in range(-SEASON_WINDOW_DAYS, SEASON_WINDOW_DAYS + 1)]
            values.append(self.mean_by_day.reindex(near).mean())
        return np.expm1(np.array(values))


class Standardiser:
    """Scale features with training mean and spread; empty values become 0 plus a 'was empty' column."""

    def fit(self, features: pd.DataFrame):
        self.columns = list(features.columns)
        self.mean = features.mean()
        self.std = features.std().replace(0, 1).fillna(1)
        self.with_missing_flag = [c for c in self.columns if features[c].isna().any()]
        return self

    def transform(self, features: pd.DataFrame) -> np.ndarray:
        scaled = ((features[self.columns] - self.mean) / self.std)
        flags = features[self.with_missing_flag].isna().astype(float).to_numpy()
        return np.hstack([scaled.fillna(0).to_numpy(), flags])


def model_columns(table: pd.DataFrame) -> list[str]:
    return [c for c in table.columns if not c.endswith("_cfs")]


class Ridge:
    """Linear regression with an L2 penalty on the change from the last known value (the main E1 baseline)."""
    name = "ridge"

    def __init__(self, alpha: float = 10.0):
        self.alpha = alpha

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        features = self.scaler.transform(rows[model_columns(rows)])
        delta = target_delta(rows, lead).to_numpy()
        self.intercept = delta.mean()
        penalty = self.alpha * np.eye(features.shape[1])
        self.weights = np.linalg.solve(features.T @ features + penalty, features.T @ (delta - self.intercept))
        return self

    def predict_cfs(self, table, lead):
        features = self.scaler.transform(table[self.scaler.columns])
        return delta_to_cfs(table, self.intercept + features @ self.weights)


class GradientBoosting:
    """LightGBM on the same features, learning the change from the last known value (ADR-036)."""
    name = "lightgbm"

    def __init__(self, leaves: int = 4, trees: int = 150, seed: int = 0):
        self.leaves, self.trees, self.seed = leaves, trees, seed

    def fit(self, table, lead):
        import lightgbm

        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.columns = model_columns(rows)
        self.model = lightgbm.LGBMRegressor(
            n_estimators=self.trees, learning_rate=0.05, num_leaves=self.leaves, min_child_samples=15,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, random_state=self.seed,
            n_jobs=1, verbose=-1)
        self.model.fit(rows[self.columns], target_delta(rows, lead))
        return self

    def predict_cfs(self, table, lead):
        return delta_to_cfs(table, self.model.predict(table[self.columns]))


def muskingum_coefficients(k_days: float, x: float) -> tuple[float, float, float]:
    """Muskingum routing weights for a one-day step: O(t) = c0 I(t) + c1 I(t-1) + c2 O(t-1)."""
    denominator = k_days * (1 - x) + 0.5
    c0 = (0.5 - k_days * x) / denominator
    c1 = (0.5 + k_days * x) / denominator
    c2 = (k_days * (1 - x) - 0.5) / denominator
    return c0, c1, c2


class MuskingumReach:
    """Route the summed upstream outflows down to one node with a linear Muskingum reach (physics reference).

    Parameters K, X, a scale and an offset are chosen on training rows. For leads beyond what the
    upstream flow already reaches, the unknown upstream flow is held at its last known value.
    Needs the columns `<upstream>_outflow_lag1..3` that tabular.build_table builds for measured upstream nodes.
    """
    name = "muskingum"
    GRID_K = (0.5, 1.0, 1.5, 2.0, 3.0)
    GRID_X = (0.0, 0.2, 0.4)

    def __init__(self, upstream_nodes: list[str]):
        self.upstream_nodes = upstream_nodes

    def upstream_flow(self, table, lag: int) -> np.ndarray:
        columns = [f"{node}_outflow_lag{lag}" for node in self.upstream_nodes]
        return np.expm1(table[columns]).sum(axis=1, min_count=1).to_numpy()

    def route(self, table, lead, k_days, x):
        """Step the reach forward from the last known outflow. Upstream flow for days not yet known is held at day T-1."""
        c0, c1, c2 = muskingum_coefficients(k_days, x)
        inflow = self.upstream_flow(table, 1)
        outflow = table["base_cfs"].to_numpy().astype(float)
        for _ in range(lead):
            outflow = (c0 + c1) * inflow + c2 * outflow
        return outflow

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        observed = rows[f"obs_h{lead}_cfs"].to_numpy()
        best = None
        for k_days in self.GRID_K:
            for x in self.GRID_X:
                routed = self.route(rows, lead, k_days, x)
                usable = ~np.isnan(routed)
                design = np.column_stack([routed[usable], np.ones(usable.sum())])
                scale, offset = np.linalg.lstsq(design, observed[usable], rcond=None)[0]
                error = np.sum((observed[usable] - design @ [scale, offset]) ** 2)
                if best is None or error < best[0]:
                    best = (error, k_days, x, scale, offset)
        _, self.k_days, self.x, self.scale, self.offset = best
        return self

    def predict_cfs(self, table, lead):
        routed = self.route(table, lead, self.k_days, self.x)
        prediction = np.maximum(self.scale * routed + self.offset, 0)
        return np.where(np.isnan(prediction), table["base_cfs"].to_numpy(), prediction)
