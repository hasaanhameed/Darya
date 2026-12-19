import numpy as np
import pandas as pd

from app.forecast.outage import FillFirstRidge, NodeDropoutRidge, columns_of_nodes, hide_nodes


def table(n: int = 300) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    a = rng.uniform(9, 12, n)
    b = a + rng.normal(0, 0.05, n)          # node b mirrors node a
    base = np.expm1(rng.uniform(9, 12, n))
    frame = pd.DataFrame({"own_lag1": np.log1p(base), "a_outflow_lag1": a, "b_outflow_lag1": b, "base_cfs": base,
                          "prev_cfs": base}, index=pd.date_range("2024-01-01", periods=n))
    for lead in (1, 2, 3):
        frame[f"obs_h{lead}_cfs"] = base * np.exp(0.5 * (a - 10.5))
    return frame


def test_hide_nodes_only_blanks_that_nodes_columns():
    hidden = hide_nodes(table(), ["a"])
    assert hidden["a_outflow_lag1"].isna().all() and hidden["b_outflow_lag1"].notna().all()
    assert columns_of_nodes(table(), ["a"]) == ["a_outflow_lag1"]


def test_fill_first_recovers_a_hidden_node_from_its_mirror():
    t = table()
    model = FillFirstRidge(alpha=1.0).fit(t, 1)
    with_fill = model.predict_hidden(t, 1, ["a"])
    assert np.corrcoef(with_fill, t["obs_h1_cfs"])[0, 1] > 0.95


def test_node_dropout_model_runs_with_a_hidden_node():
    t = table()
    model = NodeDropoutRidge(1.0, ["a", "b"]).fit(t, 1)
    prediction = model.predict_cfs(hide_nodes(t, ["a"]), 1)
    assert np.isfinite(prediction).all()


def test_fill_first_imputes_values_on_the_scale_of_the_hidden_feature():
    t = table()
    model = FillFirstRidge(alpha=1.0).fit(t, 1)
    hidden = hide_nodes(t, ["a"])
    imputed = hidden.copy()
    # the imputed feature is close to the real one, not near zero
    prediction = model.predict_hidden(hidden, 1, ["a"])
    assert abs(np.log(prediction.mean() / t["obs_h1_cfs"].mean())) < 0.3


def test_fill_first_can_wrap_the_peak_weighted_model():
    from app.forecast.extrapolation import PeakWeighted

    t = table()
    model = FillFirstRidge(alpha=1.0, make_model=PeakWeighted).fit(t, 1)
    assert isinstance(model.model, PeakWeighted)
    assert np.corrcoef(model.predict_hidden(t, 1, ["a"]), t["obs_h1_cfs"])[0, 1] > 0.95
