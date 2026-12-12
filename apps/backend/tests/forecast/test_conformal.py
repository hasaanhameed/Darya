import numpy as np
import pandas as pd

from app.forecast.conformal import (STEP_SIZES, conformity_scores, run_adaptive_conformal, split_conformal_width,
                                    widen)


def make_year(lead=2, days=200, seed=0):
    """A synthetic forecast table for one series and lead: issue days, target days, observations, a too-narrow base interval."""
    generator = np.random.default_rng(seed)
    issue = pd.date_range("2025-01-01", periods=days).to_numpy()
    target = issue + np.timedelta64(lead - 1, "D")
    y = generator.normal(0, 1, days)
    return issue, target, y, np.full(days, -0.3), np.full(days, 0.3)


def test_split_conformal_width_is_positive_when_the_base_interval_is_too_narrow():
    _, _, y, lower, upper = make_year()
    width = split_conformal_width(conformity_scores(y, lower, upper), alpha=0.2)
    new_lower, new_upper = widen(lower, upper, width)
    assert width > 0
    assert np.mean((y >= new_lower) & (y <= new_upper)) >= 0.79


def test_aci_restores_coverage_that_the_base_interval_lacks():
    issue, target, y, lower, upper = make_year(days=600)
    result = run_adaptive_conformal(issue, target, y, lower, upper, alpha=0.2)
    base_coverage = np.mean((y >= lower) & (y <= upper))
    for name in ("aci_g0.05", "agaci"):
        new_lower, new_upper = result[name]
        coverage = np.mean((y[100:] >= new_lower[100:]) & (y[100:] <= new_upper[100:]))
        assert coverage > base_coverage + 0.25
        assert abs(coverage - 0.8) < 0.08


def test_aci_never_uses_an_observation_that_was_not_yet_known():
    """Change one observation: no interval issued on or before its target day may move (it is known from the next day)."""
    for lead in (1, 2, 3):
        issue, target, y, lower, upper = make_year(lead=lead)
        changed = y.copy()
        row = 120
        changed[row] += 100.0
        original = run_adaptive_conformal(issue, target, y, lower, upper, alpha=0.2)
        poisoned = run_adaptive_conformal(issue, target, changed, lower, upper, alpha=0.2)
        last_unaffected_issue_day = target[row]                 # known only from target day + 1
        unaffected = issue <= last_unaffected_issue_day
        for name in original:
            assert np.array_equal(original[name][0][unaffected], poisoned[name][0][unaffected]), name
            assert np.array_equal(original[name][1][unaffected], poisoned[name][1][unaffected]), name
        affected = np.flatnonzero(issue == target[row] + np.timedelta64(1, "D"))
        assert not np.allclose(original["aci_g0.05"][1][affected], poisoned["aci_g0.05"][1][affected])


def test_aci_with_unsorted_rows_gives_the_same_answer():
    issue, target, y, lower, upper = make_year()
    order = np.random.default_rng(3).permutation(len(y))
    sorted_result = run_adaptive_conformal(issue, target, y, lower, upper, alpha=0.2)
    shuffled = run_adaptive_conformal(issue[order], target[order], y[order], lower[order], upper[order], alpha=0.2)
    assert np.allclose(sorted_result["agaci"][1][order], shuffled["agaci"][1])


def test_every_step_size_is_returned():
    issue, target, y, lower, upper = make_year(days=50)
    assert set(run_adaptive_conformal(issue, target, y, lower, upper, alpha=0.2)) == {f"aci_g{g}" for g in STEP_SIZES} | {"agaci"}
