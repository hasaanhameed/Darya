import numpy as np
import pandas as pd

from app.forecast.open_loop import OpenLoopRidge, build_open_loop_table, by_target_day, open_loop_features
from app.forecast.targets import TARGET_BY_KEY


def test_open_loop_features_use_no_gauge_flow_or_level(make_views, days):
    features = open_loop_features(make_views(), TARGET_BY_KEY["jinnah_outflow"])
    assert all("outflow" not in name and "inflow" not in name and "level" not in name for name in features.columns)
    assert any("glofas" in name for name in features.columns) and any("rain" in name for name in features.columns)


def test_open_loop_forecast_ignores_every_observed_flow_and_level(make_views, days):
    target = TARGET_BY_KEY["jinnah_outflow"]
    first = build_open_loop_table(make_views(0), target, (1,))
    second = build_open_loop_table(make_views(0, rewrite_from=pd.Timestamp("2022-01-01")), target, (1,))
    model = OpenLoopRidge(100.0).fit(first.iloc[40:800], 1)
    assert np.allclose(model.predict_log(first), model.predict_log(second.assign(**{c: first[c] for c in first.columns if not c.endswith("_cfs")})))
    feature_columns = [c for c in first.columns if not c.endswith("_cfs")]
    assert first[feature_columns].equals(second[feature_columns])     # the inputs themselves do not change


def test_by_target_day_moves_a_prediction_to_the_day_it_predicts(make_views, days):
    prediction = pd.Series([1.0, 2.0], index=pd.to_datetime(["2024-05-01", "2024-05-02"]))
    assert by_target_day(prediction, 3).index[0] == pd.Timestamp("2024-05-03")
    assert by_target_day(prediction, 1).index[0] == pd.Timestamp("2024-05-01")


def test_open_loop_ridge_recovers_a_seasonal_level(make_views, days):
    target = TARGET_BY_KEY["jinnah_outflow"]
    table = build_open_loop_table(make_views(1), target, (2,))
    model = OpenLoopRidge(10.0).fit(table.iloc[40:1000], 2)
    rows = table.iloc[1000:1100]
    error = np.abs(np.log1p(model.predict_cfs(rows, 2)) - np.log1p(rows["obs_h2_cfs"]))
    assert error.mean() < 0.3
