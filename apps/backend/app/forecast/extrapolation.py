"""E9: tests and training changes for forecasting flows larger than the training record (plan E9).

- `scale_flow_columns` multiplies chosen flows in a feature table, to ask "what does the model say when the
  upstream flow is 1.5 or 3 times larger?" (a stress test, outside the training range: labelled as extrapolation).
- `PeakWeighted` fits a model with larger weights on large flows (the tail-aware loss).
- `ScaledEvents` adds synthetic larger floods: a monsoon row is copied with every flow multiplied by the same factor.
  The plan routes scaled events through the E8 router; E8 did not forecast well enough to trust, so the copy keeps
  the flows consistent by scaling them together, which is exact for pass-through reaches.
"""

import numpy as np
import pandas as pd

from app.forecast.baselines import Standardiser, model_columns
from app.forecast.tabular import delta_to_cfs, log_flow, target_delta

MONSOON_MONTHS = (6, 7, 8, 9, 10)
FLOW_FEATURE_MARKERS = ("own_lag", "outflow_lag", "inflow_cfs_lag", "outflow_cfs_lag")


def is_flow_feature(column: str) -> bool:
    return any(marker in column for marker in FLOW_FEATURE_MARKERS)


def scale_flow_columns(table: pd.DataFrame, factor: float, only_prefixes: tuple | None = None) -> pd.DataFrame:
    """Multiply flows by `factor` in a feature table (features are log1p flows; base and observations are cfs)."""
    scaled = table.copy()
    for column in table.columns:
        if column in ("base_cfs", "prev_cfs") or column.startswith("obs_h"):
            if only_prefixes is None:
                scaled[column] = table[column] * factor
        elif is_flow_feature(column) and (only_prefixes is None or column.startswith(only_prefixes)):
            scaled[column] = np.log1p(np.expm1(table[column]) * factor)
    return scaled


class PeakWeighted:
    """Ridge with sample weights that grow with the observed flow rank (weight 1 for the lowest, 1 + strength at the top)."""

    def __init__(self, alpha: float, strength: float = 4.0):
        self.alpha, self.strength = alpha, strength
        self.name = "ridge_peak_weighted"

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        self.scaler = Standardiser().fit(rows[model_columns(rows)])
        features = self.scaler.transform(rows[model_columns(rows)])
        delta = target_delta(rows, lead).to_numpy()
        rank = rows[f"obs_h{lead}_cfs"].rank(pct=True).to_numpy()
        weights = 1 + self.strength * rank ** 2
        root = np.sqrt(weights)[:, None]
        mean = np.average(delta, weights=weights)
        weighted = features * root
        self.intercept = mean
        self.weights = np.linalg.solve(weighted.T @ weighted + self.alpha * np.eye(features.shape[1]),
                                       weighted.T @ ((delta - mean) * root[:, 0]))
        return self

    def predict_cfs(self, table, lead):
        return delta_to_cfs(table, self.intercept + self.scaler.transform(table[self.scaler.columns]) @ self.weights)


class ScaledEvents:
    """Fit `base_model` on the training rows plus copies of monsoon rows with all flows multiplied by each factor."""

    def __init__(self, base_model, factors=(1.5, 2.0, 3.0)):
        self.base_model, self.factors = base_model, factors
        self.name = f"{getattr(base_model, 'name', 'model')}_scaled_events"

    def fit(self, table, lead):
        rows = table[table[f"obs_h{lead}_cfs"].notna()]
        monsoon = rows[rows.index.month.isin(MONSOON_MONTHS)]
        copies = [scale_flow_columns(monsoon, factor) for factor in self.factors]
        self.base_model.fit(pd.concat([rows, *copies]), lead)
        return self

    def predict_cfs(self, table, lead):
        return self.base_model.predict_cfs(table, lead)


def upper_tail_scores(frame: pd.DataFrame, thresholds_cfs: dict[str, float]) -> pd.DataFrame:
    """On days when the observed flow is at or above the series' FFC Low flow: bias ratio and persistence-NSE."""
    rows = []
    for (model, series, lead, year), block in frame.groupby(["model", "series", "lead", "fold_year"]):
        threshold = thresholds_cfs.get(series)
        if threshold is None:
            continue
        tail = block[block["obs"] >= threshold]
        if len(tail) < 5:
            continue
        sse_model = ((tail["obs"] - tail["pred"]) ** 2).sum()
        sse_persistence = ((tail["obs"] - tail["base"]) ** 2).sum()
        rows.append({"model": model, "series": series, "lead": lead, "fold_year": year, "tail_days": len(tail),
                     "bias_ratio": float(tail["pred"].sum() / tail["obs"].sum()),
                     "tail_pnse": float(1 - sse_model / sse_persistence) if sse_persistence > 0 else np.nan})
    return pd.DataFrame(rows)
