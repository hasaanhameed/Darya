import numpy as np
import pandas as pd

from app.forecast.full_pool_rule import switch_near_full


def frames():
    days = pd.date_range("2025-07-01", periods=4)
    out = pd.DataFrame({"date": days, "lead": 1, "fold_year": 2025, "series": "o", "obs": 1.0, "pred": 100.0, "base": 1.0})
    inn = out.assign(pred=500.0)
    level = pd.Series([1540.0, 1549.0, 1550.0, 1500.0], index=days)
    return out, inn, level


def test_switches_only_near_full_pool():
    out, inn, level = frames()
    assert switch_near_full(out, inn, level, 1550.0, 2.0)["pred"].tolist() == [100.0, 500.0, 500.0, 100.0]


def test_random_control_switches_the_same_number_of_rows():
    out, inn, level = frames()
    switched = switch_near_full(out, inn, level, 1550.0, 2.0, np.random.default_rng(0))
    assert (switched["pred"] == 500.0).sum() == 2
