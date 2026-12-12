"""Input scaling statistics, computed from training years only (plan 2.2)."""

import pandas as pd


def fit_scaling(long: pd.DataFrame, train_years: list[int], test_years: list[int]) -> pd.DataFrame:
    """Mean and standard deviation per node and variable, from usable values in the training years.

    Raises if a test year is also a training year, so test-season values can never shape the scaling.
    """
    overlap = set(train_years) & set(test_years)
    if overlap:
        raise ValueError(f"Test years {sorted(overlap)} are also training years")
    rows = long[long["date"].dt.year.isin(train_years) & (long["quality_flag"] == "ok")]
    return rows.groupby(["node_id", "variable"])["value"].agg(["mean", "std"])
