"""The pass rule fixed in advance for Round 3 (docs/PLAN_ROUND3.md): a cell passes only if it clears the bar in both test years."""

import numpy as np
import pandas as pd

WINDOWS = {"may_sep": ((5, 1), (9, 30)), "early_melt": ((4, 15), (6, 30)), "jul_sep": ((7, 1), (9, 30)), "all_year": ((1, 1), (12, 31))}


def in_window(dates: pd.Series, window: str) -> np.ndarray:
    """True for dates whose month and day fall in the named window."""
    (first_month, first_day), (last_month, last_day) = WINDOWS[window]
    month_day = dates.dt.month * 100 + dates.dt.day
    return ((month_day >= first_month * 100 + first_day) & (month_day <= last_month * 100 + last_day)).to_numpy()


def passing_cells(differences: pd.DataFrame, min_difference: float, years: tuple[int, ...] = (2025, 2026)) -> list[tuple[str, int]]:
    """(series, lead) cells whose difference is at least `min_difference` with a 95% interval above 0 in every year.

    `differences` has the columns series, lead, fold_year, difference, ci_low."""
    passing = []
    for (series, lead), cell in differences.groupby(["series", "lead"]):
        by_year = cell.set_index("fold_year")
        if all(year in by_year.index and by_year.loc[year, "ci_low"] > 0 and by_year.loc[year, "difference"] >= min_difference
               for year in years):
            passing.append((series, int(lead)))
    return passing


def grid_verdict(differences: pd.DataFrame, series: list[str], min_difference_by_lead: dict[int, float], window: str,
                 years: tuple[int, ...] = (2025, 2026)) -> dict:
    """Round 6 grids (docs/PLAN_ROUND6.md): passing cells with a lead-dependent minimum, and cells clearly worse in every year."""
    cells = differences[(differences["window"] == window) & differences["series"].isin(series)
                        & differences["lead"].isin(list(min_difference_by_lead))]
    passing = [cell for lead, minimum in min_difference_by_lead.items()
               for cell in passing_cells(cells[cells["lead"] == lead], minimum, years)]
    worse = [(s, int(l)) for (s, l), cell in cells.groupby(["series", "lead"])
             if set(years) <= set(cell["fold_year"]) and (cell[cell["fold_year"].isin(years)]["ci_high"] < 0).all()]
    return {"passing": passing, "clearly_worse": worse}
