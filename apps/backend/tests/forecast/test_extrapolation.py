import numpy as np
import pandas as pd

from app.forecast.extrapolation import PeakWeighted, ScaledEvents, scale_flow_columns


def table(n: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    index = pd.date_range("2024-06-01", periods=n)
    base = rng.uniform(10000, 100000, n)
    frame = pd.DataFrame({"own_lag1": np.log1p(base), "own_lag2": np.log1p(base * 0.95), "level_ft_lag1": rng.normal(size=n),
                          "base_cfs": base, "prev_cfs": base * 0.95}, index=index)
    for lead in (1, 2, 3):
        frame[f"obs_h{lead}_cfs"] = base * (1 + 0.01 * lead)
    return frame


def test_scaling_multiplies_flows_and_leaves_levels():
    scaled = scale_flow_columns(table(), 2.0)
    assert np.allclose(np.expm1(scaled["own_lag1"]), 2 * np.expm1(table()["own_lag1"]))
    assert np.allclose(scaled["base_cfs"], 2 * table()["base_cfs"])
    assert np.allclose(scaled["level_ft_lag1"], table()["level_ft_lag1"])


def test_peak_weighted_ridge_predicts_close_to_a_proportional_flow():
    t = table()
    model = PeakWeighted(alpha=1.0).fit(t, 1)
    assert np.allclose(model.predict_cfs(t, 1), t["obs_h1_cfs"], rtol=0.02)


def test_scaled_events_model_extrapolates_a_proportional_flow():
    from app.forecast.baselines import Ridge

    t = table()
    model = ScaledEvents(Ridge(1.0)).fit(t, 1)
    big = scale_flow_columns(t, 4.0)
    assert np.allclose(model.predict_cfs(big, 1), big["obs_h1_cfs"], rtol=0.05)
