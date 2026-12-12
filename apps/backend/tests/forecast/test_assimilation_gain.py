import numpy as np
import pandas as pd

from app.forecast.assimilation_gain import gain_table, graph_effect, restrict_to_common_days


def frame_of(model: str, pred: np.ndarray, series: str = "jinnah_outflow", lead: int = 1) -> pd.DataFrame:
    dates = pd.date_range("2025-07-01", periods=len(pred))
    obs = np.arange(len(pred), dtype=float) + 100
    return pd.DataFrame({"date": dates, "series": series, "lead": lead, "fold_year": 2025, "model": model, "seed": 0,
                         "obs": obs, "base": obs - 5, "pred": pred})


def test_gain_against_the_open_loop_is_the_share_of_its_error_removed():
    obs = np.arange(40, dtype=float) + 100
    frame = pd.concat([frame_of("e7_open_loop", obs + 10), frame_of("e7_state_kalman", obs + 5)])
    table = gain_table(frame, {"jinnah_outflow": "main_stem"}).set_index("model")
    assert np.isclose(table.loc["e7_state_kalman", "skill_vs_open_loop"], 0.75)       # error halves, SSE quarters
    assert np.isclose(table.loc["e7_state_kalman", "rmse_reduction_vs_open_loop_pct"], 50.0)
    assert table.loc["e7_open_loop", "skill_vs_open_loop"] == 0


def test_persistence_nse_of_a_forecast_equal_to_persistence_is_zero():
    obs = np.arange(40, dtype=float) + 100
    table = gain_table(frame_of("e7_open_loop", obs - 5), {"jinnah_outflow": "main_stem"})
    assert np.isclose(table["pnse"].iloc[0], 0.0)


def test_restricting_to_common_days_drops_days_a_model_did_not_forecast():
    frame = pd.concat([frame_of("a", np.ones(30)), frame_of("b", np.ones(20))])
    common = restrict_to_common_days(frame, ["a", "b"])
    assert len(common[common["model"] == "a"]) == 20


def test_graph_effect_is_positive_when_graph_forecasts_are_closer():
    obs = np.arange(60, dtype=float) + 100
    frame = pd.concat([frame_of("e7_state_gain_decay", obs + 8), frame_of("e7_state_plus_graph", obs + 2)])
    effect = graph_effect(frame, ["jinnah_outflow"], resamples=20, block_days=5)
    assert effect["delta_pnse"].iloc[0] > 0
