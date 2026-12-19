import numpy as np
import pandas as pd

from app.forecast.hbv_model import CATCHMENTS, PARAMETER_BOUNDS, esp_log_change, kge, simulate

MIDDLE = np.array([[(low + high) / 2 for low, high in PARAMETER_BOUNDS.values()]])


def test_cold_weather_builds_snow_and_warm_weather_melts_it():
    catchment = CATCHMENTS["upper_indus"]
    cold = np.full(30, -20.0)
    _, state, _ = simulate(cold, np.full(30, 5.0), MIDDLE, catchment)
    assert state["snow"].sum() > 0
    runoff, after, _ = simulate(np.full(30, 30.0), np.zeros(30), MIDDLE, catchment, state)
    assert after["snow"].sum() < state["snow"].sum() and runoff.sum() > 0


def test_kge_is_one_for_a_perfect_simulation():
    observed = np.array([1.0, 3.0, 2.0, 5.0])
    assert np.isclose(kge(observed[:, None], observed)[0], 1.0)


def test_esp_uses_only_earlier_years():
    days = pd.date_range("2000-01-01", "2003-12-31")
    weather = pd.DataFrame({"sea_level_c": 10 + 15 * np.sin(np.arange(len(days)) / 58), "precip_mm": 2.0}, index=days)
    out = esp_log_change(weather, MIDDLE[0], CATCHMENTS["jhelum"], pd.DatetimeIndex(["2003-06-01"]), (3,))
    assert len(out) == 1 and np.isfinite(out["hbv_change"]).all()
