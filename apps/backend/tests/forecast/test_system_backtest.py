import numpy as np
import pandas as pd

from app.forecast.evaluation import ModelSpec
from app.forecast.extrapolation import PeakWeighted
from app.forecast.system_backtest import dark_gauge_forecasts, forward_forecasts


def table() -> pd.DataFrame:
    rng = np.random.default_rng(2)
    index = pd.date_range("2021-01-01", "2026-12-31")
    a = rng.uniform(9, 12, len(index))
    base = np.expm1(rng.uniform(9, 12, len(index)))
    frame = pd.DataFrame({"own_lag1": np.log1p(base), "a_outflow_lag1": a, "b_outflow_lag1": a + rng.normal(0, 0.05, len(index)),
                          "base_cfs": base, "prev_cfs": base}, index=index)
    for lead in (1, 2, 3):
        frame[f"obs_h{lead}_cfs"] = base * np.exp(0.5 * (a - 10.5) + rng.normal(0, 0.05, len(index)))
    return frame


SPEC = ModelSpec("pw", lambda alpha: PeakWeighted(alpha), [1.0, 10.0])


def test_forward_forecasts_use_only_earlier_years_and_give_ordered_quantiles():
    points, model, reference = forward_forecasts(SPEC, {"s": table()}, [2025], "pw")
    assert set(points["fold_year"]) == {2025}
    assert (np.diff(model.quantiles, axis=1) >= 0).all()
    assert len(model.meta) == len(reference.meta) == len(points)
    inside = ((model.meta["obs"] >= model.intervals[0.95][0]) & (model.meta["obs"] <= model.intervals[0.95][1])).mean()
    assert inside > 0.85


def test_fill_first_beats_plain_when_the_mirrored_gauge_goes_dark():
    frame = dark_gauge_forecasts(SPEC, {"s": table()}, {"s": ["a", "b"]}, {"a_dark": ["a"]}, [2025])
    error = frame.assign(error=(frame["obs"] - frame["pred"]).abs()).groupby("model")["error"].mean()
    assert error["a_dark|fill_first"] < error["a_dark|plain"]
