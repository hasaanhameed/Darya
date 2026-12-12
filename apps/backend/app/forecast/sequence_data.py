"""Input windows and targets for the neural models (E2 onward), built through the as-of rule.

For every issue day T the model sees, for each node and channel, the values of the days T-1 ... T-W
(`window_days`), but only those known at 08:00 PKT on T: each channel is read through `AsOfView.lagged`,
so a value that was not yet known is empty (and flagged 0 in the mask). Nothing here reads a day >= T
except the optional, labelled `future_rain` oracle of experiment E4.

Array shapes (T issue days, W window days, N nodes, C channels, S target series, H leads):
    values[T, W, N, C]   transformed values, 0 where unknown
    known[T, W, N, C]    1 where the value was known
    base_log[T, S]       log1p(last known flow of the series)
    delta[T, S, H]       log1p(observed) - base_log, empty where the target day has no measurement
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.forecast.panel import AsOfView
from app.forecast.reference_tables import read_node_types
from app.forecast.tabular import LEADS, latest_pass
from app.forecast.targets import MEASURED_NODES, TARGETS, Target

CFS_PER_M3S = 35.3147
FLOW_CHANNELS = ["outflow_cfs", "inflow_cfs", "level_ft"]
BASE_CHANNELS = [*FLOW_CHANNELS, "discharge_m3s", "catchment_rainfall_mm", "local_rainfall_mm"]
SATELLITE_CHANNELS = ["flood_area_km2", "pass_age_days"]
LOG_CHANNELS = {"outflow_cfs", "inflow_cfs", "discharge_m3s", "catchment_rainfall_mm", "local_rainfall_mm",
                "flood_area_km2"}
NODE_IDS = read_node_types()["node_id"].tolist()


@dataclass
class SequenceData:
    dates: pd.DatetimeIndex
    node_ids: list[str]
    channels: list[str]
    values: np.ndarray
    known: np.ndarray
    day_of_year: np.ndarray       # [T, 2] sin and cos
    targets: list[Target]
    base_log: np.ndarray
    delta: np.ndarray
    obs_cfs: np.ndarray           # [T, S, H]
    base_cfs: np.ndarray          # [T, S]
    future_rain: np.ndarray | None = None   # [T, N, 3] observed rain on days T..T+2: the E4 upper-bound oracle only

    @property
    def window_days(self) -> int:
        return self.values.shape[1]


def transform(channel: str, raw: pd.DataFrame) -> pd.DataFrame:
    if channel == "discharge_m3s":
        return np.log1p(raw * CFS_PER_M3S)
    if channel in LOG_CHANNELS:
        return np.log1p(raw)
    return raw


def satellite_frames(views: dict[str, AsOfView], index: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """Latest Sentinel-1 flood area and its age per node: the reaches that end at a node are summed there."""
    flood = pd.DataFrame(np.nan, index=index, columns=NODE_IDS)
    age = pd.DataFrame(np.nan, index=index, columns=NODE_IDS)
    view = views["flood_area_km2"]
    for reach_id in view.observed.columns:
        downstream = reach_id.split("_", 1)[1]
        if downstream not in NODE_IDS:
            continue
        value, days_old = latest_pass(view, reach_id)
        flood[downstream] = flood[downstream].fillna(0) + value.reindex(index)
        age[downstream] = days_old.reindex(index).combine_first(age[downstream])
    return {"flood_area_km2": flood, "pass_age_days": age}


def channel_frame(views: dict[str, AsOfView], channel: str, k: int, index: pd.DatetimeIndex,
                  satellite: dict[str, pd.DataFrame] | None) -> pd.DataFrame:
    """The channel's value k days before each issue day for every node (empty when unknown)."""
    if channel in SATELLITE_CHANNELS:
        return satellite[channel].shift(0).reindex(index)  # already as-of: latest_pass applies the delay
    frame = views[channel].lagged(k).reindex(index)
    return frame.reindex(columns=NODE_IDS)


def build_sequence_data(views: dict[str, AsOfView], issue_days: pd.DatetimeIndex, window_days: int,
                        channels: list[str], with_future_rain: bool = False) -> SequenceData:
    satellite = satellite_frames(views, issue_days) if set(channels) & set(SATELLITE_CHANNELS) else None
    values = np.zeros((len(issue_days), window_days, len(NODE_IDS), len(channels)), dtype=np.float32)
    known = np.zeros_like(values)
    for channel_number, channel in enumerate(channels):
        for step in range(window_days):
            k = window_days - step  # oldest day first
            raw = channel_frame(views, channel, k, issue_days, satellite)
            frame = transform(channel, raw) if channel not in SATELLITE_CHANNELS else (
                np.log1p(raw) if channel == "flood_area_km2" else raw)
            array = frame.to_numpy(dtype=np.float32)
            known[:, step, :, channel_number] = ~np.isnan(array)
            values[:, step, :, channel_number] = np.nan_to_num(array)
    day_of_year = issue_days.dayofyear.to_numpy()
    seasonal = np.stack([np.sin(2 * np.pi * day_of_year / 365.25), np.cos(2 * np.pi * day_of_year / 365.25)], axis=1)

    base_log = np.zeros((len(issue_days), len(TARGETS)), dtype=np.float32)
    base_cfs = np.full((len(issue_days), len(TARGETS)), np.nan)
    obs_cfs = np.full((len(issue_days), len(TARGETS), len(LEADS)), np.nan)
    for number, target in enumerate(TARGETS):
        view = views[target.variable]
        base_cfs[:, number] = view.lagged(1)[target.node_id].reindex(issue_days).to_numpy()
        for lead in LEADS:
            obs_cfs[:, number, lead - 1] = view.observed[target.node_id].shift(-(lead - 1)).reindex(issue_days).to_numpy()
    base_log = np.log1p(base_cfs)
    delta = np.log1p(obs_cfs) - base_log[:, :, None]

    future_rain = None
    if with_future_rain:  # ORACLE: rain on days T, T+1, T+2 is not known at the issue time (E4 upper bound only)
        rain = views["catchment_rainfall_mm"].observed.reindex(columns=NODE_IDS)
        future_rain = np.stack([np.log1p(rain.shift(-d).reindex(issue_days).to_numpy()) for d in range(3)], axis=2)
        future_rain = np.nan_to_num(future_rain).astype(np.float32)
    return SequenceData(issue_days, NODE_IDS, channels, values, known, seasonal.astype(np.float32), list(TARGETS),
                        base_log.astype(np.float32), delta.astype(np.float32), obs_cfs, base_cfs, future_rain)


def usable_issue_days(views: dict[str, AsOfView]) -> pd.DatetimeIndex:
    """Issue days from the first to the last WAPDA day whose last known flow exists for at least one target."""
    flows = pd.concat([views["outflow_cfs"].lagged(1)[MEASURED_NODES], views["inflow_cfs"].lagged(1)[MEASURED_NODES]], axis=1)
    return flows.index[flows.notna().any(axis=1)]


class Scaler:
    """Per node and channel mean and spread of the known values in the training days only (no test-year statistics)."""

    def fit(self, data: SequenceData, train_rows: np.ndarray) -> "Scaler":
        values = data.values[train_rows].astype(np.float64)
        known = data.known[train_rows].astype(bool)
        counts = known.sum(axis=(0, 1))
        total = np.where(known, values, 0).sum(axis=(0, 1))
        self.mean = np.where(counts > 0, total / np.maximum(counts, 1), 0)
        squares = np.where(known, (values - self.mean) ** 2, 0).sum(axis=(0, 1))
        std = np.sqrt(squares / np.maximum(counts, 1))
        self.std = np.where(std > 1e-6, std, 1.0)
        return self

    def transform(self, data: SequenceData, rows: np.ndarray) -> np.ndarray:
        scaled = (data.values[rows] - self.mean) / self.std
        return np.where(data.known[rows].astype(bool), scaled, 0).astype(np.float32)
