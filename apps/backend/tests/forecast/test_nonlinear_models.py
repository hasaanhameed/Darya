import numpy as np
import pandas as pd

from app.forecast.nonlinear_models import Analogues, RbfKernelRidge


def table(n: int = 300, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    base = np.expm1(rng.uniform(9, 11, n))
    a = rng.uniform(-2, 2, n)
    t = pd.DataFrame({"own_lag1": np.log1p(base), "a_x": a, "base_cfs": base}, index=pd.date_range("2023-01-01", periods=n))
    t["obs_h1_cfs"] = np.expm1(np.log1p(base) + 0.3 * np.abs(a))         # a nonlinear response
    return t


def error(model, train, test):
    return np.mean(np.abs(np.log1p(model.fit(train, 1).predict_cfs(test, 1)) - np.log1p(test["obs_h1_cfs"])))


def test_both_models_learn_a_nonlinear_change_better_than_no_change():
    train, test = table(300, 1), table(100, 2)
    no_change = np.mean(np.abs(np.log1p(test["base_cfs"]) - np.log1p(test["obs_h1_cfs"])))
    assert error(RbfKernelRidge((0.1, 0.5)), train, test) < no_change / 2
    assert error(Analogues(10), train, test) < no_change / 2
