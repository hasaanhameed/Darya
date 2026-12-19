"""R2 and R3 (docs/PLAN_ROUND6.md): change a forecast frame using only what is known at each issue time.

A frame has one row per series, lead, test year and target day, with obs, pred and base (last known flow) in cfs.
"""

import numpy as np
import pandas as pd

MIN_PAIRS = 30


def mean_with_persistence(frame: pd.DataFrame) -> pd.DataFrame:
    """R2: the mean of the forecast and persistence on the log scale."""
    combined = frame.copy()
    combined["pred"] = np.expm1((np.log1p(frame["pred"]) + np.log1p(frame["base"])) / 2)
    return combined


def error_corrected(frame: pd.DataFrame, error_age_days: int = 0) -> pd.DataFrame:
    """R3: add phi x (a known earlier log error of the same series and lead) to each forecast.

    For lead h and target day D the newest known error is the one for target day D - h (the day before the issue day);
    `error_age_days` moves it further back (the control). phi is fitted by least squares on the pairs known at the
    issue time, and stays 0 until MIN_PAIRS pairs are known."""
    parts = []
    for (_, lead), block in frame.groupby(["series", "lead"]):
        block = block.sort_values("date").copy()
        error = pd.Series(np.log1p(block["obs"].to_numpy()) - np.log1p(block["pred"].to_numpy()), index=block["date"].to_numpy())
        error = error[~error.index.duplicated()]
        shift = pd.Timedelta(days=lead + error_age_days)
        earlier = error.reindex(error.index - shift).to_numpy()
        pairs = pd.DataFrame({"x": earlier, "y": error.to_numpy()}, index=error.index).dropna()
        cumulative = pairs.assign(xy=pairs["x"] * pairs["y"], xx=pairs["x"] ** 2)[["xy", "xx"]].cumsum()
        counts = np.arange(1, len(pairs) + 1)
        targets = pd.DatetimeIndex(block["date"])
        known = np.searchsorted(pairs.index.to_numpy(), (targets - pd.Timedelta(days=lead)).to_numpy(), side="right") - 1
        phi = np.zeros(len(block))
        usable = (known >= 0)
        usable[usable] = counts[known[usable]] >= MIN_PAIRS
        phi[usable] = cumulative["xy"].to_numpy()[known[usable]] / cumulative["xx"].to_numpy()[known[usable]]
        latest = error.reindex(targets - shift).fillna(0).to_numpy()
        block["pred"] = np.expm1(np.log1p(block["pred"].to_numpy()) + phi * latest)
        parts.append(block)
    return pd.concat(parts, ignore_index=True)
