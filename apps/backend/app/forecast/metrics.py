"""The shared evaluation module (plan 2.5). Every experiment scores its forecasts through this file.

All functions take plain arrays or one table of forecasts with the columns
`date` (the forecast target day), `series`, `lead`, `obs`, `pred`, `base` (the last known value, so the
persistence forecast), all in cfs. Nothing here fits anything.
"""

import numpy as np
import pandas as pd
from scipy import stats

CATEGORIES = ["low", "medium", "high", "very_high", "exceptional"]


def persistence_nse(obs: np.ndarray, pred: np.ndarray, base: np.ndarray) -> float:
    """1 - SSE(model) / SSE(persistence). Above 0 beats persistence; the headline score."""
    sse_persistence = np.sum((obs - base) ** 2)
    return float("nan") if sse_persistence == 0 else float(1 - np.sum((obs - pred) ** 2) / sse_persistence)


def nse(obs: np.ndarray, pred: np.ndarray) -> float:
    denominator = np.sum((obs - obs.mean()) ** 2)
    return float("nan") if denominator == 0 else float(1 - np.sum((obs - pred) ** 2) / denominator)


def kge(obs: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    """Kling-Gupta efficiency with r, alpha (spread ratio) and beta (bias ratio). Read KGE against -0.41, not 0."""
    if len(obs) < 3 or obs.std() == 0 or pred.std() == 0:
        return {"kge": float("nan"), "kge_r": float("nan"), "kge_alpha": float("nan"), "kge_beta": float("nan")}
    r = float(np.corrcoef(obs, pred)[0, 1])
    alpha = float(pred.std() / obs.std())
    beta = float(pred.mean() / obs.mean())
    return {"kge": 1 - float(np.sqrt((r - 1) ** 2 + (alpha - 1) ** 2 + (beta - 1) ** 2)),
            "kge_r": r, "kge_alpha": alpha, "kge_beta": beta}


def high_flow_bias_percent(obs: np.ndarray, pred: np.ndarray, top_share: float = 0.02) -> float:
    """FHV: volume bias over the days with the top 2% of observed flow."""
    count = max(1, int(np.ceil(len(obs) * top_share)))
    top = np.argsort(obs)[-count:]
    return float(100 * (pred[top].sum() - obs[top].sum()) / obs[top].sum())


def score_block(block: pd.DataFrame) -> dict[str, float]:
    """The deterministic scores for one set of forecasts (one series, lead and period)."""
    obs, pred, base = block["obs"].to_numpy(), block["pred"].to_numpy(), block["base"].to_numpy()
    if len(obs) < 3:
        return {"n": len(obs)}
    return {
        "n": len(obs), "pnse": persistence_nse(obs, pred, base),
        "rmse_cfs": float(np.sqrt(np.mean((obs - pred) ** 2))), "mae_cfs": float(np.mean(np.abs(obs - pred))),
        "nse": nse(obs, pred), **kge(obs, pred), "fhv_pct": high_flow_bias_percent(obs, pred),
    }


def monsoon_peak_errors(block: pd.DataFrame) -> list[dict[str, float]]:
    """Per year, the observed peak and the forecast's peak within the monsoon: size error (%) and timing (days).

    The forecast peak is searched within +-2 days of the observed peak, as the plan asks for timing.
    """
    rows = []
    daily = block.set_index("date").sort_index()
    for year, part in daily.groupby(daily.index.year):
        if len(part) < 20:
            continue
        observed_day = part["obs"].idxmax()
        window = part.loc[observed_day - pd.Timedelta(days=2): observed_day + pd.Timedelta(days=2)]
        forecast_day = window["pred"].idxmax()
        rows.append({"year": year, "obs_peak_cfs": part["obs"].max(), "pred_peak_cfs": window["pred"].max(),
                     "peak_error_pct": 100 * (window["pred"].max() - part["obs"].max()) / part["obs"].max(),
                     "peak_timing_days": (forecast_day - observed_day).days})
    return rows


def categorical_scores(obs: pd.Series, pred: pd.Series, threshold_cfs: float) -> dict[str, float]:
    """Hits, misses and false alarms for 'flow at or above the threshold', matched within +-1 day.

    `obs` and `pred` are indexed by date. A forecast of exceedance is a hit when the observed flow
    exceeds the threshold on that day or on the day before or after.
    """
    days = pd.date_range(obs.index.min(), obs.index.max(), freq="D")
    observed = (obs.reindex(days) >= threshold_cfs).fillna(False).to_numpy()
    forecast = (pred.reindex(days) >= threshold_cfs).fillna(False).to_numpy()
    near_observed = observed | np.roll(observed, 1) | np.roll(observed, -1)
    near_forecast = forecast | np.roll(forecast, 1) | np.roll(forecast, -1)
    hits = int(np.sum(observed & near_forecast))
    misses = int(np.sum(observed & ~near_forecast))
    false_alarms = int(np.sum(forecast & ~near_observed))
    events = hits + misses
    return {
        "event_days": events, "hits": hits, "misses": misses, "false_alarms": false_alarms,
        "pod": hits / events if events else float("nan"),
        "far": false_alarms / (hits + false_alarms) if hits + false_alarms else float("nan"),
        "csi": hits / (hits + misses + false_alarms) if events + false_alarms else float("nan"),
        "frequency_bias": (hits + false_alarms) / events if events else float("nan"),
    }


def category_of(flow_cfs: np.ndarray, thresholds_cfs: list[float]) -> np.ndarray:
    """0 = below Low, 1 = Low ... 5 = Exceptional."""
    return np.searchsorted(np.array(thresholds_cfs), flow_cfs, side="right")


def diebold_mariano(loss_a: np.ndarray, loss_b: np.ndarray, horizon: int) -> tuple[float, float]:
    """Diebold-Mariano test on daily loss differences (a minus b); negative statistic means a is better.

    Uses the Newey-West variance with horizon-1 lags and the small-sample correction of Harvey et al.
    """
    difference = loss_a - loss_b
    n = len(difference)
    if n < 10 or np.allclose(difference, 0):
        return float("nan"), float("nan")
    centred = difference - difference.mean()
    variance = np.sum(centred ** 2) / n
    for lag in range(1, max(horizon, 1)):
        variance += 2 * (1 - lag / horizon) * np.sum(centred[lag:] * centred[:-lag]) / n
    if variance <= 0:
        return float("nan"), float("nan")
    statistic = difference.mean() / np.sqrt(variance / n)
    statistic *= np.sqrt((n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n)
    return float(statistic), float(2 * stats.t.sf(abs(statistic), df=n - 1))


def holm_correction(p_values: list[float]) -> list[float]:
    """Holm-adjusted p-values (NaN stays NaN)."""
    values = np.array(p_values, dtype=float)
    adjusted = np.full(len(values), np.nan)
    valid = np.flatnonzero(~np.isnan(values))
    order = valid[np.argsort(values[valid])]
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, (len(order) - rank) * values[index])
        adjusted[index] = min(1.0, running)
    return adjusted.tolist()


def block_bootstrap_delta(model: pd.DataFrame, reference: pd.DataFrame, statistic, block_days: int = 10,
                          resamples: int = 500, seed: int = 0) -> tuple[float, float, float]:
    """(estimate, low, high): a 95% interval for statistic(model) - statistic(reference).

    Both tables hold the same forecast days, indexed by date. Days are resampled in blocks so that
    neighbouring days stay together (plan 2.5). `statistic(table)` returns one number.
    """
    dates = model.index.intersection(reference.index).sort_values()
    model, reference = model.loc[dates], reference.loc[dates]
    estimate = statistic(model) - statistic(reference)
    n = len(dates)
    if n < 2 * block_days:
        return estimate, float("nan"), float("nan")
    generator = np.random.default_rng(seed)
    block_count = int(np.ceil(n / block_days))
    deltas = []
    for _ in range(resamples):
        starts = generator.integers(0, n - block_days + 1, size=block_count)
        positions = (starts[:, None] + np.arange(block_days)[None, :]).ravel()[:n]
        deltas.append(statistic(model.iloc[positions]) - statistic(reference.iloc[positions]))
    low, high = np.nanpercentile(deltas, [2.5, 97.5])
    return float(estimate), float(low), float(high)


def pnse_of_table(table: pd.DataFrame) -> float:
    return persistence_nse(table["obs"].to_numpy(), table["pred"].to_numpy(), table["base"].to_numpy())
