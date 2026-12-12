import numpy as np
import pandas as pd

from app.forecast.panel import AsOfView, minimum_lags_by_variable
from app.forecast.sequence_data import BASE_CHANNELS, NODE_IDS, Scaler, build_sequence_data

DAYS = pd.date_range("2024-01-01", periods=80)
MEASURED = ["tarbela", "ghazi_barotha", "warsak", "jinnah", "chashma", "mangla"]


def views_from(seed: int, change_from: pd.Timestamp | None = None) -> dict[str, AsOfView]:
    generator = np.random.default_rng(seed)
    lags = minimum_lags_by_variable()
    views = {}
    for channel in BASE_CHANNELS:
        columns = MEASURED if channel in ("outflow_cfs", "inflow_cfs", "level_ft") else NODE_IDS
        values = pd.DataFrame(generator.uniform(1, 100, (len(DAYS), len(columns))), index=DAYS, columns=columns)
        if change_from is not None:
            values.loc[change_from:] = 12345.0  # rewrite the future
        views[channel] = AsOfView(values, lags[channel])
    return views


def test_rewriting_days_from_the_issue_day_onward_does_not_change_the_inputs():
    issue = pd.Timestamp("2024-02-20")
    before = build_sequence_data(views_from(1), pd.DatetimeIndex([issue]), 10, BASE_CHANNELS)
    after = build_sequence_data(views_from(1, change_from=issue), pd.DatetimeIndex([issue]), 10, BASE_CHANNELS)
    assert np.array_equal(before.values, after.values)
    assert np.array_equal(before.known, after.known)
    assert np.array_equal(before.base_cfs, after.base_cfs)


def test_values_that_were_not_yet_known_are_flagged_unknown():
    issue = pd.DatetimeIndex([pd.Timestamp("2024-02-20")])
    data = build_sequence_data(views_from(2), issue, 10, BASE_CHANNELS)
    rain = BASE_CHANNELS.index("catchment_rainfall_mm")
    glofas = BASE_CHANNELS.index("discharge_m3s")
    assert data.known[0, -1, :, rain].sum() == 0       # day T-1 rain: known only from T-2 (38 h delay)
    assert data.known[0, -2, :, rain].all()
    assert data.known[0, -4, :, glofas].sum() == 0     # GloFAS: known only from lag 5
    assert data.known[0, -5, :, glofas].all()


def test_scaler_uses_only_the_training_rows():
    issue_days = pd.DatetimeIndex(DAYS[30:70])
    data = build_sequence_data(views_from(3), issue_days, 10, BASE_CHANNELS)
    train = np.arange(0, 20)
    first = Scaler().fit(data, train)
    data.values[20:] += 1000  # change the held-out rows
    second = Scaler().fit(data, train)
    assert np.allclose(first.mean, second.mean) and np.allclose(first.std, second.std)
