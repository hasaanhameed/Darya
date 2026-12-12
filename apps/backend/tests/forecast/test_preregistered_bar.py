import pandas as pd

from app.forecast.preregistered_bar import in_window, passing_cells


def test_a_cell_passes_only_when_both_years_clear_the_bar():
    table = pd.DataFrame({"series": ["a"] * 4, "lead": [7, 7, 14, 14], "fold_year": [2025, 2026, 2025, 2026],
                          "difference": [0.1, 0.08, 0.2, 0.01], "ci_low": [0.02, 0.01, 0.05, 0.0]})
    assert passing_cells(table, 0.05) == [("a", 7)]


def test_a_cell_missing_one_year_does_not_pass():
    table = pd.DataFrame({"series": ["a"], "lead": [7], "fold_year": [2025], "difference": [0.5], "ci_low": [0.2]})
    assert passing_cells(table, 0.05) == []


def test_windows_use_month_and_day_only():
    dates = pd.Series(pd.to_datetime(["2025-04-30", "2025-05-01", "2025-09-30", "2025-10-01"]))
    assert in_window(dates, "may_sep").tolist() == [False, True, True, False]
