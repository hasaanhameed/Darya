import pandas as pd
import pytest

from app.forecast.normalisation import fit_scaling


def make_long() -> pd.DataFrame:
    days = pd.date_range("2023-01-01", "2025-12-31")
    return pd.DataFrame({"date": days, "node_id": "tarbela", "variable": "outflow_cfs",
                         "value": 100.0, "quality_flag": "ok"})


def test_test_season_values_do_not_change_the_scaling():
    long = make_long()
    before = fit_scaling(long, train_years=[2023, 2024], test_years=[2025])
    long.loc[long["date"].dt.year == 2025, "value"] = 1e9  # a huge test-season value
    after = fit_scaling(long, train_years=[2023, 2024], test_years=[2025])
    pd.testing.assert_frame_equal(before, after)


def test_refuses_a_test_year_among_training_years():
    with pytest.raises(ValueError):
        fit_scaling(make_long(), train_years=[2023, 2025], test_years=[2025])


def test_ignores_excluded_values():
    long = make_long()
    long.loc[0, ["value", "quality_flag"]] = [1e9, "exclude"]
    scaling = fit_scaling(long, train_years=[2023], test_years=[2025])
    assert scaling.loc[("tarbela", "outflow_cfs"), "mean"] == 100
