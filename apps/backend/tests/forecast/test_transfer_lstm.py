import numpy as np
import pandas as pd
import torch

from app.forecast.transfer_lstm import FlowLSTM, predict, samples, train

DAYS = pd.date_range("2020-01-01", periods=400)
WEATHER = pd.DataFrame({"sea_level_c": np.arange(400.0), "precip_mm": 1.0}, index=DAYS)
SCALE = (np.array([0.0, 0.0]), np.array([1.0, 1.0]))


def test_targets_are_log_changes_from_the_day_before_the_issue_day():
    flow = pd.Series(np.exp(np.arange(400) / 100), index=DAYS)
    x, y = samples(flow, WEATHER, DAYS[[100]], (3,), 0.0, SCALE)
    assert np.isclose(y[0, 0], np.log1p(flow.iloc[102]) - np.log1p(flow.iloc[99]), atol=1e-5)
    assert x.shape == (1, 60, 5) and np.isclose(x[0, -1, 1], 100 - 1 - 4)     # newest weather is from T-5


def test_a_network_learns_a_constant_change():
    torch.manual_seed(0)
    x = np.random.default_rng(0).normal(size=(300, 60, 5)).astype(np.float32)
    y = np.full((300, 3), 0.2, dtype=np.float32)
    model = train(FlowLSTM(), x, y, epochs=30, learning_rate=1e-2, seed=0)
    assert np.allclose(predict([model], x[:5]), 0.2, atol=0.05)
