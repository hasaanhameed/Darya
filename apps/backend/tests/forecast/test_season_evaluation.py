import numpy as np
import pandas as pd

from app.forecast.evaluation import ModelSpec
from app.forecast.season_evaluation import choose_parameter, season_frame


class ScaledPersistence:
    """Predicts the last known value times `parameter`; the fit records which seasons it saw."""
    fits: list = []

    def __init__(self, parameter):
        self.parameter = parameter

    def fit(self, table, lead):
        ScaledPersistence.fits.append(set(table.index.year))
        return self

    def predict_cfs(self, table, lead):
        return table["base_cfs"].to_numpy() * self.parameter


def season_table():
    days = pd.DatetimeIndex([d for year in (2015, 2016, 2017) for d in pd.date_range(f"{year}-07-01", f"{year}-10-31")])
    base = np.linspace(100, 200, len(days))
    return pd.DataFrame({"base_cfs": base, "obs_h1_cfs": base * 2}, index=days)


def test_choose_parameter_picks_the_lowest_error_on_the_other_seasons():
    spec = ModelSpec("scaled", ScaledPersistence, [1.0, 2.0, 3.0])
    assert choose_parameter(spec, season_table(), 1, [2015, 2016]) == 2.0


def test_held_out_season_is_never_fitted_on():
    ScaledPersistence.fits = []
    frame = season_frame(ModelSpec("scaled", ScaledPersistence, [1.0]), {"x": season_table()}, [2015, 2016], [1])
    assert set(frame["fold_year"]) == {2015, 2016}
    assert ScaledPersistence.fits == [{2016}, {2015}]  # each fold fits on the other listed season only
