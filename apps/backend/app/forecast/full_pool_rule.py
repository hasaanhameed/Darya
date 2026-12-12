"""R6: near full pool a dam must pass its inflow (docs/PLAN_ROUND6.md).

If the last known level is within `margin_ft` of the dam's full level, the outflow forecast becomes the inflow forecast
for the same target day and lead; otherwise the outflow forecast is kept.
"""

import numpy as np
import pandas as pd

FULL_LEVEL_FT = {"tarbela": 1550.0, "mangla": 1242.0}


def switch_near_full(outflow: pd.DataFrame, inflow: pd.DataFrame, level_ft: pd.Series, full_ft: float, margin_ft: float,
                     random_days: np.random.Generator | None = None) -> pd.DataFrame:
    """Outflow forecasts of one dam with the full-pool switch applied.

    `outflow` and `inflow` are forecast frames (date = target day) of one dam; `level_ft` is the level known on each issue
    day. With `random_days`, the same number of rows is switched at random rows of the same frame instead (the control)."""
    keys = ["date", "lead", "fold_year"]
    merged = outflow.merge(inflow[keys + ["pred"]].rename(columns={"pred": "inflow_pred"}), on=keys, how="left")
    issue_days = merged["date"] - pd.to_timedelta(merged["lead"] - 1, unit="D")
    near_full = (level_ft.reindex(issue_days).to_numpy() >= full_ft - margin_ft) & merged["inflow_pred"].notna().to_numpy()
    if random_days is not None:
        chosen = np.zeros(len(merged), dtype=bool)
        candidates = np.flatnonzero(merged["inflow_pred"].notna().to_numpy())
        chosen[random_days.choice(candidates, size=near_full.sum(), replace=False)] = True
        near_full = chosen
    merged["pred"] = np.where(near_full, merged["inflow_pred"], merged["pred"])
    return merged.drop(columns="inflow_pred")
