import numpy as np
import pandas as pd

from app.forecast.foundation_models import context_matrix, forecast_rows, usable_contexts
from app.forecast.panel import AsOfView


def make_view(minimum_lag: int, days: int = 200) -> AsOfView:
    index = pd.date_range("2024-01-01", periods=days)
    return AsOfView(pd.DataFrame({"n": np.arange(days, dtype=float)}, index=index), minimum_lag)


def test_context_ends_the_day_before_the_issue_day():
    view = make_view(1)
    contexts = context_matrix(view, "n", 64)
    issue_position = 150
    row = contexts.iloc[issue_position].to_numpy()
    assert row[-1] == issue_position - 1          # day T-1 is the newest value
    assert row[0] == issue_position - 64
    assert np.nanmax(row) < issue_position


def test_context_hides_values_the_as_of_rule_does_not_allow():
    view = make_view(5)
    row = context_matrix(view, "n", 64).iloc[150].to_numpy()
    assert np.isnan(row[-4:]).all()               # lags 1 to 4 are not yet known
    assert row[-5] == 145


def test_forecast_rows_trims_leading_empty_values_and_returns_three_leads():
    seen = []

    def fake_predictor(contexts):
        seen.extend(len(c) for c in contexts)
        return np.array([[c[-1], c[-1] + 1, -5.0] for c in contexts])

    contexts = usable_contexts(context_matrix(make_view(1), "n", 64))
    result = forecast_rows(contexts, fake_predictor, batch_size=50)
    assert list(result.columns) == ["lead1", "lead2", "lead3"]
    assert len(result) == len(contexts) and (result["lead3"] == 0).all()
    assert min(seen) >= 14 and max(seen) == 64
    first_row = result.iloc[0]
    assert first_row["lead1"] == contexts.iloc[0].dropna().iloc[-1]
