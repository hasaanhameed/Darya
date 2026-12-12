"""R8: an LSTM pretrained on GloFAS simulated flow and fine-tuned on the gauges (docs/PLAN_ROUND6.md, amendment 2).

A sample is one issue day T: 60 days of log flow up to T-1 (minus the series' mean), weather up to T-5 (ERA5 latency) and
the day of year; the targets are the log changes from T-1 to T+h-1 for each lead h.
"""

import numpy as np
import pandas as pd
import torch
from torch import nn

WINDOW_DAYS = 60
WEATHER_LAG_DAYS = 4                  # the weather at window position t is from day t-4, so the newest is T-5
FILL_GAP_DAYS = 5


class FlowLSTM(nn.Module):
    def __init__(self, inputs: int = 5, hidden: int = 32, outputs: int = 3):
        super().__init__()
        self.lstm = nn.LSTM(inputs, hidden, batch_first=True)
        self.head = nn.Linear(hidden, outputs)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        return self.head(out[:, -1])


def samples(flow_cfs: pd.Series, weather: pd.DataFrame, issue_days: pd.DatetimeIndex, leads: tuple[int, ...],
            mean_log_flow: float, weather_scale: tuple[np.ndarray, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Inputs (days, 60, 5) and targets (days, leads); a row with a gap in its inputs is all NaN."""
    days = pd.date_range(issue_days.min() - pd.Timedelta(days=WINDOW_DAYS + WEATHER_LAG_DAYS),
                         issue_days.max() + pd.Timedelta(days=max(leads)))
    log_flow = np.log1p(flow_cfs.reindex(days).ffill(limit=FILL_GAP_DAYS)) - mean_log_flow
    raw_flow = np.log1p(flow_cfs.reindex(days))
    mean, std = weather_scale
    scaled = ((weather.reindex(days)[["sea_level_c", "precip_mm"]] - mean) / std).to_numpy()
    angle = 2 * np.pi * days.dayofyear.to_numpy() / 365.25
    position = days.get_indexer(issue_days)
    window = position[:, None] + np.arange(-WINDOW_DAYS, 0)           # days T-60 .. T-1
    x = np.concatenate([log_flow.to_numpy()[window][..., None], scaled[window - WEATHER_LAG_DAYS],
                        np.sin(angle)[window][..., None], np.cos(angle)[window][..., None]], axis=2)
    last = raw_flow.to_numpy()[position - 1]
    y = np.stack([raw_flow.to_numpy()[position + lead - 1] - last for lead in leads], axis=1)
    x[np.isnan(x).any(axis=(1, 2))] = np.nan
    return x.astype(np.float32), y.astype(np.float32)


def train(model: FlowLSTM, x: np.ndarray, y: np.ndarray, epochs: int, learning_rate: float, seed: int) -> FlowLSTM:
    """Masked mean squared error on the known targets; rows with gaps in their inputs are skipped."""
    keep = ~np.isnan(x).any(axis=(1, 2)) & ~np.isnan(y).all(axis=1)
    x, y = torch.from_numpy(x[keep]), torch.from_numpy(y[keep])
    generator = torch.Generator().manual_seed(seed)
    optimiser = torch.optim.Adam(model.parameters(), lr=learning_rate)
    for _ in range(epochs):
        for batch in torch.randperm(len(x), generator=generator).split(256):
            known = ~torch.isnan(y[batch])
            loss = ((model(x[batch]) - torch.nan_to_num(y[batch])) ** 2)[known].mean()
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()
    return model


def predict(models: list[FlowLSTM], x: np.ndarray) -> np.ndarray:
    """Mean prediction of several trained networks; NaN where the inputs have a gap."""
    out = np.full((len(x), models[0].head.out_features), np.nan, dtype=np.float32)
    ok = ~np.isnan(x).any(axis=(1, 2))
    with torch.no_grad():
        out[ok] = np.mean([m(torch.from_numpy(x[ok])).numpy() for m in models], axis=0)
    return out
