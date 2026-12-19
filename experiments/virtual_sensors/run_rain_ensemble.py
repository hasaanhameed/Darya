"""Ensembles of saved rain predictions.

- ensemble_mean: plain mean of the chosen models
- ensemble_stack: non-negative least-squares weights. For each fold, the weights are fitted on the
  other folds' scored stations only, so a fold's own stations never set its weights.

Run: python run_rain_ensemble.py model_a model_b [...]
"""

import sys

import numpy as np
from scipy.optimize import nnls

from rain_data import N_FOLDS, PRED_DIR, load_predictions


def main(models):
    frames = [load_predictions(m).sort_values(["fold", "date", "station_id"]).reset_index(drop=True)
              for m in models]
    base = frames[0][["date", "station_id", "fold", "obs_mm"]].copy()
    preds = np.column_stack([f["pred_mm"].to_numpy() for f in frames])
    folds = base["fold"].to_numpy()
    mean = preds.mean(1)
    stack = np.zeros(len(base))
    for fold in range(N_FOLDS):
        other = folds != fold
        weights, _ = nnls(preds[other], base["obs_mm"].to_numpy()[other])
        stack[folds == fold] = preds[folds == fold] @ weights
        print(f"fold {fold} weights: " + ", ".join(f"{m}={w:.2f}" for m, w in zip(models, weights)))
    suffix = models[0][models[0].index("@"):] if "@" in models[0] else ""  # keep the variant, e.g. @allyears
    for name, pred in [(f"ensemble_mean{suffix}", mean), (f"ensemble_stack{suffix}", stack)]:
        for fold in range(N_FOLDS):
            part = base[folds == fold].assign(pred_mm=np.clip(pred[folds == fold], 0, None))
            part.to_pickle(PRED_DIR / f"{name}__fold{fold}.pkl")


if __name__ == "__main__":
    main(sys.argv[1:])
