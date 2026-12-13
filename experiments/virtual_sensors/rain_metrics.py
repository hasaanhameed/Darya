"""Scores for rain virtual-gauge predictions. All values in mm/day."""

import numpy as np
import pandas as pd

WET_MM = 1.0
HEAVY_MM = 20.0
VERY_HEAVY_MM = 50.0


def categorical_scores(obs, pred, threshold):
    hit = np.sum((obs >= threshold) & (pred >= threshold))
    miss = np.sum((obs >= threshold) & (pred < threshold))
    false_alarm = np.sum((obs < threshold) & (pred >= threshold))
    csi = hit / max(hit + miss + false_alarm, 1)
    pod = hit / max(hit + miss, 1)
    far = false_alarm / max(hit + false_alarm, 1)
    return csi, pod, far


def kge(obs, pred):
    r = np.corrcoef(obs, pred)[0, 1]
    alpha = pred.std() / obs.std()
    beta = pred.mean() / obs.mean()
    return 1 - np.sqrt((r - 1) ** 2 + (alpha - 1) ** 2 + (beta - 1) ** 2)


def score(frame: pd.DataFrame) -> dict:
    obs = frame["obs_mm"].to_numpy()
    pred = frame["pred_mm"].to_numpy()
    heavy = obs >= HEAVY_MM
    wet_csi, wet_pod, wet_far = categorical_scores(obs, pred, WET_MM)
    heavy_csi, heavy_pod, heavy_far = categorical_scores(obs, pred, HEAVY_MM)
    vheavy_csi, _, _ = categorical_scores(obs, pred, VERY_HEAVY_MM)
    monthly = frame.assign(month=frame["date"].dt.to_period("M")).groupby(["station_id", "month"])[
        ["obs_mm", "pred_mm"]].sum()
    return {
        "n": len(frame),
        "rmse_mm": float(np.sqrt(np.mean((pred - obs) ** 2))),
        "mae_mm": float(np.mean(np.abs(pred - obs))),
        "bias_pct": float(100 * (pred.sum() - obs.sum()) / obs.sum()),
        "r": float(np.corrcoef(obs, pred)[0, 1]),
        "kge": float(kge(obs, pred)),
        "wet_csi": float(wet_csi),
        "wet_far": float(wet_far),
        "heavy20_csi": float(heavy_csi),
        "heavy20_pod": float(heavy_pod),
        "heavy20_far": float(heavy_far),
        "heavy50_csi": float(vheavy_csi),
        "heavy20_rmse_mm": float(np.sqrt(np.mean((pred[heavy] - obs[heavy]) ** 2))),
        "monthly_total_r": float(np.corrcoef(monthly["obs_mm"], monthly["pred_mm"])[0, 1]),
    }


def per_station_nse(frame: pd.DataFrame) -> pd.Series:
    def nse(group):
        obs, pred = group["obs_mm"], group["pred_mm"]
        spread = ((obs - obs.mean()) ** 2).sum()
        return np.nan if spread == 0 else 1 - ((pred - obs) ** 2).sum() / spread
    return frame.groupby("station_id").apply(nse, include_groups=False).dropna()
