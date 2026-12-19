"""E10 zero-shot foundation model: Chronos-Bolt forecasts each target series from its own history (plan E10, route a).

The context for the forecast issued on day T is the series' last `context_days` values read through
`AsOfView.lagged(k)` for k = context_days ... 1, so it ends with day T-1 and never includes a value the
as-of rule hides. The model forecasts 3 steps, which are days T, T+1, T+2, that is leads 1, 2, 3.
Nothing is trained, so no fold or seed is involved. Flows stay in cfs; Chronos scales each context itself.
"""

import numpy as np
import pandas as pd

from app.forecast.panel import AsOfView
from app.forecast.tabular import LEADS

MIN_CONTEXT_VALUES = 14
PREDICTION_LENGTH = max(LEADS)


def context_matrix(view: AsOfView, node: str, context_days: int) -> pd.DataFrame:
    """One row per issue day; columns are the last `context_days` days, oldest first. Hidden values are NaN."""
    columns = {f"lag{k}": view.lagged(k)[node] for k in range(context_days, 0, -1)}
    return pd.DataFrame(columns)


def usable_contexts(contexts: pd.DataFrame) -> pd.DataFrame:
    """Issue days with enough known values in the context."""
    return contexts[contexts.notna().sum(axis=1) >= MIN_CONTEXT_VALUES]


def forecast_rows(contexts: pd.DataFrame, predict_median, batch_size: int = 64) -> pd.DataFrame:
    """Median forecast for leads 1..3 for every row of `contexts`, in cfs (columns lead1..lead3).

    `predict_median(list of 1-D float arrays)` returns an array (rows, 3). Leading empty values are dropped
    from each context (a model sees only the recorded history).
    """
    predictions = []
    for start in range(0, len(contexts), batch_size):
        batch = contexts.iloc[start:start + batch_size].to_numpy(dtype=float)
        trimmed = []
        for row in batch:
            first_known = np.flatnonzero(~np.isnan(row))[0]
            trimmed.append(row[first_known:])
        predictions.append(np.asarray(predict_median(trimmed)))
    result = np.vstack(predictions)
    return pd.DataFrame(np.maximum(result, 0.0), index=contexts.index, columns=[f"lead{lead}" for lead in LEADS])


def chronos_median_predictor(model_name: str, threads: int = 3):
    """A function for `forecast_rows` that runs Chronos-Bolt on CPU (downloads the weights on first use)."""
    import torch
    from chronos import BaseChronosPipeline

    torch.set_num_threads(threads)
    pipeline = BaseChronosPipeline.from_pretrained(model_name, device_map="cpu", dtype=torch.float32)

    def predict(contexts):
        tensors = [torch.tensor(context, dtype=torch.float32) for context in contexts]
        quantiles, _ = pipeline.predict_quantiles(tensors, prediction_length=PREDICTION_LENGTH, quantile_levels=[0.5])
        return quantiles[:, :, 0].numpy()          # (contexts, 3): the median of each step
    return predict
