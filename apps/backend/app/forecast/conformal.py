"""Conformal prediction intervals for E6: a frozen split-conformal width and adaptive conformal inference (ACI).

Everything works on one interval at a time, `[lower, upper]`, in the log1p(flow) scale, with a nominal
miscoverage `alpha` (0.2 for the 80% interval, 0.05 for 95%). The base interval comes from the quantiles
of a probabilistic model at levels alpha/2 and 1 - alpha/2. The conformity score of a past forecast is
how far the observation fell outside that base interval (negative when inside): max(lower - y, y - upper).
A conformal width `w` widens the interval to [lower - w, upper + w] (conformalised quantile regression).

ACI (Gibbs and Candes 2021) keeps a running miscoverage level alpha_t. Every time an observation becomes
known, alpha_t moves by gamma * (alpha - miss), where miss is 1 if the interval issued for that day missed.
The width is then the (1 - alpha_t) quantile of the recent scores. AgACI (Zaffran 2022) runs several step
sizes gamma and mixes their bounds with weights that follow each one's recent pinball loss.

No-leakage rule: a forecast issued on day T for target day d may use an observation only if it was known
at issue time. The value for day d is known from day d + 1, so at issue day T only forecasts whose target
day is at most T - 1 are learned from.
"""

import numpy as np

STEP_SIZES = (0.005, 0.01, 0.02, 0.05)
SCORE_WINDOW = 90            # number of most recent known scores used for the width
MIN_HISTORY = 10             # fewer known scores than this: no widening yet
AGGREGATION_DISCOUNT = 0.97  # forgetting factor of each step size's pinball loss
AGGREGATION_RATE = 10.0      # weight of a step size is exp(-rate * discounted loss)


def conformity_scores(y: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    return np.maximum(lower - y, y - upper)


def split_conformal_width(scores: np.ndarray, alpha: float) -> float:
    """The finite-sample (1 - alpha) quantile of calibration scores, fixed once and used for every later day."""
    n = len(scores)
    if n == 0:
        return 0.0
    level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    return float(np.quantile(scores, level, method="higher"))


def widen(lower: np.ndarray, upper: np.ndarray, width) -> tuple[np.ndarray, np.ndarray]:
    new_lower, new_upper = lower - width, upper + width
    return np.minimum(new_lower, new_upper), np.maximum(new_lower, new_upper)


def pinball(y: float, prediction: float, level: float) -> float:
    return max(level * (y - prediction), (level - 1) * (y - prediction))


def mixing_weights(losses: list[float]) -> np.ndarray:
    """Weights proportional to exp(-rate * loss), shifted by the smallest loss so that large losses cannot underflow."""
    losses = np.array(losses)
    weights = np.exp(-AGGREGATION_RATE * (losses - losses.min()))
    return weights / weights.sum()


class AdaptiveConformal:
    """ACI for one series and lead, with one step size. Call `interval` at issue time and `learn` when the observation is known."""

    def __init__(self, alpha: float, gamma: float):
        self.alpha, self.gamma = alpha, gamma
        self.alpha_now = alpha
        self.scores: list[float] = []

    def width(self) -> float:
        if len(self.scores) < MIN_HISTORY:
            return 0.0
        level = float(np.clip(1 - self.alpha_now, 0.0, 1.0))   # level 1 (alpha_t <= 0) uses the largest score, a finite cap
        return float(np.quantile(self.scores[-SCORE_WINDOW:], level))

    def interval(self, lower: float, upper: float) -> tuple[float, float]:
        width = self.width()
        new_lower, new_upper = lower - width, upper + width
        return min(new_lower, new_upper), max(new_lower, new_upper)

    def learn(self, y: float, base_lower: float, base_upper: float, issued_lower: float, issued_upper: float) -> None:
        missed = not (issued_lower <= y <= issued_upper)
        self.alpha_now += self.gamma * (self.alpha - missed)
        self.scores.append(float(conformity_scores(y, base_lower, base_upper)))


def run_adaptive_conformal(issue_days: np.ndarray, target_days: np.ndarray, y: np.ndarray, base_lower: np.ndarray,
                           base_upper: np.ndarray, alpha: float, step_sizes=STEP_SIZES) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """ACI intervals for one series and lead over one test year, one row per issued forecast.

    Returns {"aci_g<gamma>": (lower, upper), ..., "agaci": (lower, upper)}. `y` is read only through
    `learn`, and only for forecasts with target_day <= issue_day - 1 (the observation is known the day after).
    """
    order_by_issue = np.argsort(issue_days, kind="stable")
    order_by_target = np.argsort(target_days, kind="stable")
    experts = {gamma: AdaptiveConformal(alpha, gamma) for gamma in step_sizes}
    issued = {gamma: (np.zeros(len(y)), np.zeros(len(y))) for gamma in step_sizes}
    mixed = (np.zeros(len(y)), np.zeros(len(y)))   # the bounds of the mix as issued, stored per row
    loss_lower = {gamma: 0.0 for gamma in step_sizes}
    loss_upper = {gamma: 0.0 for gamma in step_sizes}
    next_to_learn = 0
    one_day = np.timedelta64(1, "D")
    for i in order_by_issue:
        while next_to_learn < len(y) and target_days[order_by_target[next_to_learn]] <= issue_days[i] - one_day:
            j = order_by_target[next_to_learn]
            for gamma, expert in experts.items():
                expert.learn(y[j], base_lower[j], base_upper[j], issued[gamma][0][j], issued[gamma][1][j])
                loss_lower[gamma] = AGGREGATION_DISCOUNT * loss_lower[gamma] + pinball(y[j], issued[gamma][0][j], alpha / 2)
                loss_upper[gamma] = AGGREGATION_DISCOUNT * loss_upper[gamma] + pinball(y[j], issued[gamma][1][j], 1 - alpha / 2)
            next_to_learn += 1
        for gamma, expert in experts.items():
            issued[gamma][0][i], issued[gamma][1][i] = expert.interval(base_lower[i], base_upper[i])
        weights_lower = mixing_weights([loss_lower[g] for g in step_sizes])
        weights_upper = mixing_weights([loss_upper[g] for g in step_sizes])
        mixed[0][i] = np.dot(weights_lower, [issued[g][0][i] for g in step_sizes])
        mixed[1][i] = np.dot(weights_upper, [issued[g][1][i] for g in step_sizes])
    result = {f"aci_g{gamma}": issued[gamma] for gamma in step_sizes}
    result["agaci"] = (mixed[0], np.maximum(mixed[0], mixed[1]))
    return result
