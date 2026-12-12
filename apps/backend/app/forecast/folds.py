"""Train and test splits for the measured years (ADR-033).

Each fold holds out one calendar year. Training rows from the year itself are removed, and so are rows
within `purge_days` of it on either side, because an input window reaches back that far (plan 2.1).
"""

import pandas as pd

PRIMARY_TEST_YEARS = [2022, 2025]            # the plan's test seasons: scored, never tuned on
SUPPLEMENTARY_YEARS = [2023, 2024, 2026]     # extra folds, also used to choose hyperparameters
ALL_FOLD_YEARS = PRIMARY_TEST_YEARS + SUPPLEMENTARY_YEARS
MONSOON_MONTHS = [7, 8, 9]
PURGE_DAYS = 30


def split_dates(issue_dates: pd.DatetimeIndex, test_year: int, purge_days: int = PURGE_DAYS):
    """(train_dates, test_dates) for the issue dates that exist, holding out `test_year`."""
    test_start = pd.Timestamp(test_year, 1, 1)
    test_end = pd.Timestamp(test_year, 12, 31)
    test = issue_dates[issue_dates.year == test_year]
    too_close = (issue_dates >= test_start - pd.Timedelta(days=purge_days)) & (
        issue_dates <= test_end + pd.Timedelta(days=purge_days))
    return issue_dates[~too_close], test


def inner_validation_years(test_year: int) -> list[int]:
    """Years that score the hyperparameter choices for the fold holding out `test_year`.

    Only supplementary years, so a primary test season never decides a setting. The fits for these
    scores also leave `test_year` out, so its data never reaches the choice (see `train_dates`)."""
    return [year for year in SUPPLEMENTARY_YEARS if year != test_year]


def is_monsoon(dates: pd.DatetimeIndex) -> pd.Series:
    return pd.Series(dates.month.isin(MONSOON_MONTHS), index=dates)


def train_dates(issue_dates: pd.DatetimeIndex, held_out_years: list[int], purge_days: int = PURGE_DAYS) -> pd.DatetimeIndex:
    """Issue dates for fitting when every year in `held_out_years` is kept out, with a purge gap around each."""
    keep = pd.Series(True, index=issue_dates)
    for year in held_out_years:
        start = pd.Timestamp(year, 1, 1) - pd.Timedelta(days=purge_days)
        end = pd.Timestamp(year, 12, 31) + pd.Timedelta(days=purge_days)
        keep &= ~((issue_dates >= start) & (issue_dates <= end))
    return issue_dates[keep.to_numpy()]
