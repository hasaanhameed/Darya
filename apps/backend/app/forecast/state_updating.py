"""State updating of the open-loop twin from the latest observations (E7, rung 3).

The open-loop twin predicts the absolute log1p flow of the target day. At issue day T we know its past
errors ("residuals") for days T-1, T-2, ...: observed minus open-loop, in log1p units. A state update
estimates the current error of the twin from the last few residuals and carries it forward to the target
day T + lead - 1, shrinking it as the lead grows. Two ways to do that:

    GainDecayUpdate  correction = gain(lead) * weighted mean of the last `days` residuals, the weight of
                     day T-k being decay**(k-1). The gain is fitted per lead by least squares.
    KalmanUpdate     the residual is a hidden state that decays by `persistence` each day and is seen with
                     noise. A Kalman filter over the last `days` residuals gives the state at day T-1, and
                     the correction is persistence**lead times that state.

Every residual is read through `AsOfView.lagged(k)` with k >= 1, so none uses an observation from day >= T.
"""

import numpy as np
import pandas as pd

from app.forecast.panel import AsOfView
from app.forecast.targets import Target

MAX_RESIDUAL_DAYS = 7


def residual_history(views: dict[str, AsOfView], target: Target, open_loop_log_by_target_day: pd.Series,
                     max_days: int = MAX_RESIDUAL_DAYS) -> pd.DataFrame:
    """Residual of day T-k (observed minus open-loop, log1p units) for k = 1..max_days; one row per issue day T.

    `open_loop_log_by_target_day` is indexed by the day each open-loop value predicts (see open_loop.by_target_day).
    """
    view = views[target.variable]
    open_loop = open_loop_log_by_target_day.reindex(view.filled.index)
    columns = {}
    for k in range(1, max_days + 1):
        observed_log = np.log1p(view.lagged(k)[target.node_id])
        columns[k] = observed_log - open_loop.shift(k)
    return pd.DataFrame(columns)


def target_residual(table: pd.DataFrame, open_loop_log_by_issue_day: pd.Series, lead: int) -> pd.Series:
    """The error the update must predict: log1p(observed target day) - open-loop prediction, per issue day."""
    return np.log1p(table[f"obs_h{lead}_cfs"]) - open_loop_log_by_issue_day


def weighted_recent_residual(history: pd.DataFrame, days: int, decay: float) -> pd.Series:
    """Weighted mean of the residuals of days T-1 .. T-days (weight decay**(k-1)), over the days that are known."""
    weights = pd.Series({k: decay ** (k - 1) for k in range(1, days + 1)})
    recent = history[list(weights.index)]
    known = recent.notna()
    total_weight = known.mul(weights, axis=1).sum(axis=1)
    weighted_sum = recent.fillna(0).mul(weights, axis=1).sum(axis=1)
    return (weighted_sum / total_weight).where(total_weight > 0)


class GainDecayUpdate:
    """Correction = fitted gain times the weighted mean of the last residuals. One instance per series and lead."""
    name = "state_gain_decay"

    def __init__(self, days: int = 3, decay: float = 0.8):
        self.days, self.decay = days, decay

    def fit(self, history: pd.DataFrame, residual_to_predict: pd.Series) -> "GainDecayUpdate":
        recent = weighted_recent_residual(history, self.days, self.decay)
        usable = recent.notna() & residual_to_predict.notna()
        x, y = recent[usable].to_numpy(), residual_to_predict[usable].to_numpy()
        self.gain = float(x @ y / (x @ x)) if len(x) > 0 and x @ x > 0 else 0.0
        return self

    def correction(self, history: pd.DataFrame, lead: int | None = None) -> pd.Series:
        """Log1p units to add to the open-loop value; 0 where no residual is known. (The gain already belongs to one lead.)"""
        recent = weighted_recent_residual(history, self.days, self.decay)
        return (self.gain * recent).fillna(0.0)


class KalmanUpdate:
    """A Kalman filter on the residual (hidden state with daily persistence), then decay to the target day."""
    name = "state_kalman"

    def __init__(self, noise_ratio: float = 0.3, days: int = MAX_RESIDUAL_DAYS):
        """`noise_ratio` is the process noise variance divided by the observation noise variance."""
        self.noise_ratio, self.days = noise_ratio, days

    def fit(self, history: pd.DataFrame, residual_to_predict: pd.Series | None = None) -> "KalmanUpdate":
        """The daily persistence is the least-squares slope of the residual of day T-1 on that of day T-2."""
        newer, older = history[1], history[2]
        usable = newer.notna() & older.notna()
        x, y = older[usable].to_numpy(), newer[usable].to_numpy()
        slope = float(x @ y / (x @ x)) if len(x) > 0 and x @ x > 0 else 0.0
        self.persistence = float(np.clip(slope, 0.0, 0.999))
        return self

    def state_estimate(self, history: pd.DataFrame) -> pd.Series:
        """Filtered residual state at day T-1, run from the oldest residual (T-days) to the newest (T-1)."""
        state = np.zeros(len(history))
        variance = np.ones(len(history))
        for k in range(self.days, 0, -1):
            state = self.persistence * state
            variance = self.persistence ** 2 * variance + self.noise_ratio
            seen = history[k].to_numpy()
            has_value = ~np.isnan(seen)
            gain = variance / (variance + 1.0)
            state = np.where(has_value, state + gain * (np.nan_to_num(seen) - state), state)
            variance = np.where(has_value, (1 - gain) * variance, variance)
        return pd.Series(state, index=history.index)

    def correction(self, history: pd.DataFrame, lead: int) -> pd.Series:
        return self.persistence ** lead * self.state_estimate(history)


def corrected_cfs(open_loop_log_by_issue_day: pd.Series, correction_log: pd.Series) -> np.ndarray:
    """Forecast in cfs from the open-loop log value and a correction in log1p units."""
    return np.maximum(np.expm1((open_loop_log_by_issue_day + correction_log).to_numpy()), 0)
