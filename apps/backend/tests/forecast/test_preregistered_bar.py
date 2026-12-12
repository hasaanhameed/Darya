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


def test_grid_verdict_uses_the_minimum_of_each_lead_and_lists_clearly_worse_cells():
    from app.forecast.preregistered_bar import grid_verdict
    rows = []
    for year in (2025, 2026):
        rows += [{"window": "may_sep", "series": "a", "lead": 1, "fold_year": year, "difference": 0.04, "ci_low": 0.01, "ci_high": 0.1},
                 {"window": "may_sep", "series": "a", "lead": 7, "fold_year": year, "difference": 0.04, "ci_low": 0.01, "ci_high": 0.1},
                 {"window": "may_sep", "series": "b", "lead": 7, "fold_year": year, "difference": -0.2, "ci_low": -0.3, "ci_high": -0.1}]
    verdict = grid_verdict(pd.DataFrame(rows), ["a", "b"], {1: 0.03, 7: 0.05}, "may_sep")
    assert verdict == {"passing": [("a", 1)], "clearly_worse": [("b", 7)]}
