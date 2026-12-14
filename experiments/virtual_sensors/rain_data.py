"""Shared data for the rain virtual-gauge experiments.

The task: estimate one day's rainfall at a station that the model has never seen,
from the same day's readings at other stations.

Split (fixed for every model):
- Stations are split into 5 folds. In fold f, the fold's stations are hidden completely:
  they are never a training target and never a neighbour.
- Training uses days up to TRAIN_END; scoring uses days from TEST_START (includes the 2010 flood).
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

CACHE_DIR = Path("C:/Darya/data/derived/virtual_sensors")
PRED_DIR = CACHE_DIR / "predictions"
RESULTS_DIR = Path(__file__).parent / "results"

TRAIN_END = pd.Timestamp("2009-12-31")
TEST_START = pd.Timestamp("2010-01-01")
N_FOLDS = 5
FOLD_SEED = 42
EARTH_RADIUS_KM = 6371.0

# Experiment variants: (fold scheme, fraction of visible gauges kept, train on all years, fold seed)
VARIANTS = {
    "main": ("random", 1.0, False, FOLD_SEED),
    "block": ("block", 1.0, False, FOLD_SEED),  # folds are 5 contiguous regions, not random stations
    "thin75": ("random", 0.75, False, FOLD_SEED),  # a random 25% of the visible gauges removed from the network
    "thin50": ("random", 0.50, False, FOLD_SEED),
    "thin25": ("random", 0.25, False, FOLD_SEED),
    "allyears": ("random", 1.0, True, FOLD_SEED),  # visible gauges' 2010-2015 days also used for training
    # "main" with other random station folds, to check that results do not depend on one split
    "seed1": ("random", 1.0, False, 1),
    "seed2": ("random", 1.0, False, 2),
    "seed3": ("random", 1.0, False, 3),
    "seed4": ("random", 1.0, False, 4),
}


@dataclass
class RainData:
    dates: pd.DatetimeIndex  # one per row of `rain`
    station_ids: np.ndarray  # one per column of `rain`
    rain: np.ndarray  # days x stations, mm, NaN where no clean reading
    lat: np.ndarray
    lon: np.ndarray
    elevation_m: np.ndarray
    distance_km: np.ndarray  # stations x stations
    fold_of_station: np.ndarray  # 0..N_FOLDS-1
    variant: str
    removed: np.ndarray  # gauges taken out of the network in the thinning variants

    def visible_stations(self, fold: int) -> np.ndarray:
        """Stations a model may use in this fold: not hidden, not removed."""
        return (self.fold_of_station != fold) & ~self.removed

    @property
    def is_train_day(self) -> np.ndarray:
        if VARIANTS[self.variant][2]:
            return np.ones(len(self.dates), bool)
        return np.asarray(self.dates <= TRAIN_END)

    @property
    def is_test_day(self) -> np.ndarray:
        return np.asarray(self.dates >= TEST_START)


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def random_station_folds(n_stations: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    folds = np.arange(n_stations) % N_FOLDS
    rng.shuffle(folds)
    return folds


def block_station_folds(lat, lon) -> np.ndarray:
    """5 contiguous regions: k-means on projected coordinates, clusters ordered by latitude."""
    from sklearn.cluster import KMeans
    xy = np.column_stack([lon * np.cos(np.radians(30.0)), lat])
    labels = KMeans(N_FOLDS, n_init=20, random_state=FOLD_SEED).fit_predict(xy)
    order = np.argsort([lat[labels == k].mean() for k in range(N_FOLDS)])
    return np.argsort(order)[labels]


def load_rain_data(variant: str = "main") -> RainData:
    scheme, keep_fraction, _, seed = VARIANTS[variant]
    stations = pd.read_csv(CACHE_DIR / "pmd_stations.csv")
    rain_long = pd.read_pickle(CACHE_DIR / "pmd_rainfall_clean.pkl")
    wide = rain_long.pivot(index="observed_on", columns="station_id", values="rainfall_mm")
    wide = wide.reindex(pd.date_range(wide.index.min(), wide.index.max(), freq="D"))
    stations = stations.set_index("id").loc[wide.columns]
    lat = stations["lat"].to_numpy()
    lon = stations["lon"].to_numpy()
    distance = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    folds = random_station_folds(len(wide.columns), seed) if scheme == "random" else block_station_folds(lat, lon)
    # Thinning: removed gauges are never neighbours or training targets. Hidden (scored) gauges are kept,
    # so every density is scored on exactly the same test rows.
    removed = np.random.default_rng(seed + 1).random(len(folds)) >= keep_fraction
    return RainData(
        dates=wide.index,
        station_ids=wide.columns.to_numpy(),
        rain=wide.to_numpy(dtype=np.float64),
        lat=lat,
        lon=lon,
        elevation_m=stations["elevation_m"].to_numpy(dtype=np.float64),
        distance_km=distance,
        fold_of_station=folds,
        variant=variant,
        removed=removed,
    )


def test_targets(data: RainData, fold: int) -> tuple[np.ndarray, np.ndarray]:
    """(day index, station index) pairs scored in this fold: test days, hidden stations with a reading,
    and at least one visible station reporting that day."""
    hidden = data.fold_of_station == fold
    visible_reporting = (~np.isnan(data.rain[:, data.visible_stations(fold)])).any(axis=1)
    usable_day = data.is_test_day & visible_reporting
    days, stations = np.nonzero(~np.isnan(data.rain) & usable_day[:, None] & hidden[None, :])
    return days, stations


def prediction_file(data: RainData, model_name: str, fold: int) -> Path:
    if data.variant != "main":
        model_name = f"{model_name}@{data.variant}"
    return PRED_DIR / f"{model_name}__fold{fold}.pkl"


def save_predictions(data: RainData, model_name: str, fold: int, days, stations, pred_mm) -> None:
    PRED_DIR.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame({
        "date": data.dates[days],
        "station_id": data.station_ids[stations],
        "fold": fold,
        "obs_mm": data.rain[days, stations],
        "pred_mm": np.clip(pred_mm, 0, None),
    })
    frame.to_pickle(prediction_file(data, model_name, fold))


def load_predictions(model_name: str) -> pd.DataFrame:
    files = sorted(PRED_DIR.glob(f"{model_name}__fold*.pkl"))
    if len(files) != N_FOLDS:
        raise FileNotFoundError(f"{model_name}: found {len(files)} of {N_FOLDS} folds")
    return pd.concat([pd.read_pickle(f) for f in files], ignore_index=True)
