import numpy as np
import pandas as pd

from app.forecast import glofas_benchmark as gb
from app.forecast.panel import AsOfView


def test_fit_log_line_recovers_a_power_law_and_stays_monotone():
    glofas = np.linspace(1000, 100000, 200)
    measured = 2.0 * glofas
    line = gb.fit_log_line(glofas, measured)
    assert np.allclose(gb.apply_log_line(line, glofas), np.expm1(line[0] + line[1] * np.log1p(glofas)))
    assert line[1] > 0
    assert gb.fit_log_line(glofas, 5000 - glofas / 100)[1] >= 0


def test_anchored_forecast_adds_the_glofas_change_and_never_goes_below_zero():
    out = gb.anchored_forecast(np.array([100.0, 10.0]), np.array([50.0, 50.0]), np.array([80.0, 20.0]))
    assert out.tolist() == [130.0, 0.0]


def test_glofas_is_converted_from_m3s_to_cfs():
    view = AsOfView(pd.DataFrame({"a": [1.0, 2.0]}, index=pd.date_range("2024-01-01", periods=2)), 5)
    assert np.allclose(gb.glofas_cfs(view)["a"], [35.3147, 70.6294])


def test_legal_input_is_empty_before_lag_five():
    index = pd.date_range("2024-01-01", periods=12)
    view = AsOfView(pd.DataFrame({"a": np.arange(12.0)}, index=index), 5)
    assert view.lagged(4)["a"].isna().all()
    assert view.lagged(5)["a"].iloc[5] == 0.0


def test_on_identical_rows_drops_rows_missing_for_any_model():
    rows = pd.DataFrame({"series": "s", "lead": 1, "fold_year": 2022,
                         "date": pd.to_datetime(["2022-07-01", "2022-07-02", "2022-07-01"]),
                         "model": ["a", "a", "b"]})
    kept = gb.on_identical_rows(rows)
    assert len(kept) == 2 and set(kept["date"]) == {pd.Timestamp("2022-07-01")}


def test_peak_ratio_compares_glofas_with_the_measured_monsoon_peak():
    days = pd.date_range("2022-07-01", "2022-09-30")
    measured = {"outflow_cfs": pd.DataFrame({"n": np.linspace(100, 200, len(days))}, index=days)}
    glofas = pd.DataFrame({"n": np.full(len(days), 50.0)}, index=days)
    out = gb.monsoon_peak_ratios(measured, glofas, [2022], {"n_outflow": ("outflow_cfs", "n")})
    assert out["ratio_monsoon_peak"].iloc[0] == 0.25
