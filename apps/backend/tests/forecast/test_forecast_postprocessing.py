import numpy as np
import pandas as pd

from app.forecast.forecast_postprocessing import error_corrected, mean_with_persistence


def frame(errors: np.ndarray, lead: int = 1) -> pd.DataFrame:
    days = pd.date_range("2025-01-01", periods=len(errors))
    pred = np.full(len(errors), 1000.0)
    return pd.DataFrame({"date": days, "series": "s", "lead": lead, "fold_year": 2025,
                         "obs": np.expm1(np.log1p(pred) + errors), "pred": pred, "base": pred})


def test_mean_with_persistence_is_the_geometric_middle():
    f = frame(np.zeros(3))
    f["base"] = 4000.0
    assert np.allclose(np.log1p(mean_with_persistence(f)["pred"]), (np.log1p(1000.0) + np.log1p(4000.0)) / 2)


def test_persistent_errors_are_corrected_and_nothing_is_used_before_it_is_known():
    rng = np.random.default_rng(0)
    errors = np.zeros(300)
    for i in range(1, 300):
        errors[i] = 0.9 * errors[i - 1] + rng.normal(0, 0.1)
    f = frame(errors)
    corrected = error_corrected(f)
    after = np.abs(np.log1p(corrected["obs"]) - np.log1p(corrected["pred"]))[100:].mean()
    before = np.abs(errors[100:]).mean()
    assert after < before * 0.7
    assert np.allclose(corrected["pred"][:31], f["pred"][:31])          # phi stays 0 until 30 pairs are known
