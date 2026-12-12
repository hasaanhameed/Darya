import numpy as np
import pandas as pd

from app.forecast.release_hurdle import Hurdle, hurdle_frame, momentum


def release_table(n: int = 400, seed: int = 0) -> pd.DataFrame:
    """A release that holds, except that it jumps up by 40% on days when an inflow signal is high (visible in the features)."""
    rng = np.random.default_rng(seed)
    index = pd.date_range("2022-07-01", periods=n)
    rise = rng.random(n) < 0.2
    base = np.full(n, 20000.0)
    inflow = np.where(rise, 3.0, 0.0) + rng.normal(0, 0.1, n)
    frame = pd.DataFrame({"own_lag1": np.log1p(base), "inflow_signal": inflow, "base_cfs": base, "prev_cfs": base}, index=index)
    for lead in (1, 2, 3):
        frame[f"obs_h{lead}_cfs"] = np.where(rise, base * 1.4, base)
    return frame


def test_the_hurdle_learns_when_the_release_moves_and_holds_otherwise():
    table = release_table()
    model = Hurdle(alpha=1.0, mode="hard").fit(table, 1)
    prediction = model.predict_cfs(table, 1)
    moved = (table["obs_h1_cfs"] > table["base_cfs"]).to_numpy()
    assert np.allclose(prediction[moved], 28000, rtol=0.05)
    assert np.allclose(prediction[~moved], 20000, rtol=0.01)


def test_expected_mode_stays_between_hold_and_the_full_move():
    table = release_table()
    prediction = Hurdle(alpha=1000.0, mode="expected").fit(table, 1).predict_cfs(table, 1)
    assert prediction.min() >= 19999 and prediction.max() <= 28001


def test_a_release_that_never_moves_is_held():
    table = release_table()
    for lead in (1, 2, 3):
        table[f"obs_h{lead}_cfs"] = table["base_cfs"]
    prediction = Hurdle(alpha=1.0).fit(table, 1).predict_cfs(table, 1)
    assert np.allclose(prediction, table["base_cfs"])


def test_momentum_is_the_size_of_the_last_change():
    table = pd.DataFrame({"base_cfs": [100.0, 200.0, np.nan], "prev_cfs": [100.0, 100.0, 100.0]})
    result = momentum(table)
    assert result[0] == 0 and result[1] > 0.6 and result[2] == 0


def test_hurdle_frame_scores_the_held_out_year_and_flags_the_events():
    table = release_table(n=1500)
    frame = hurdle_frame({"dam_outflow": table}, [2023], [1.0, 100.0], forward=False, leads=(1,))
    assert set(frame["model"]) == {"hurdle_expected", "hurdle_hard"}
    assert frame["event"].any() and (frame["fold_year"] == 2023).all()
    assert frame["probability"].between(0, 1).all()


def test_forward_frame_scores_the_test_year_from_earlier_years():
    table = release_table(n=1500)
    frame = hurdle_frame({"dam_outflow": table}, [2025], [1.0], forward=True, leads=(1,))
    assert not frame.empty and (frame["fold_year"] == 2025).all()
