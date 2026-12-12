"""Train and run the neural model over the cross-validation folds (plan 2.1, ADR-033, ADR-037).

A *job* is one model configuration, one held-out year and one seed. Jobs are independent, so
`run_jobs` spreads them over processes. The number of epochs is chosen inside each fold on the
supplementary years only (`select_epochs`), exactly like the hyperparameters of E1.
"""

import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from app.forecast import folds
from app.forecast.neural_models import ForecastNet, NetConfig
from app.forecast.sequence_data import FLOW_CHANNELS, NODE_IDS, Scaler, SequenceData
from app.forecast.targets import TARGETS

_CACHE: dict[str, SequenceData] = {}
_TABLES: dict[str, dict] = {}


@dataclass(frozen=True)
class Job:
    arm: str
    config: NetConfig
    test_year: int
    seed: int
    data_file: str
    epochs: int | None = None          # None: the number chosen by select_epochs for this fold
    outage_nodes: tuple = ()           # E5: nodes whose observations are hidden at test time
    outage_channels: str = "all"       # "all" or "flows"
    return_curve: bool = False
    train_extra_years_out: tuple = ()  # years also held out of training (inner selection)
    validation_year: int | None = None
    tables_file: str | None = None     # E1 feature tables, needed when the config uses the ridge offset


def load_data(path: str) -> SequenceData:
    if path not in _CACHE:
        with open(path, "rb") as handle:
            _CACHE[path] = pickle.load(handle)
    return _CACHE[path]


def ridge_offsets(data: SequenceData, tables_file: str, alphas_file: str, train_dates: pd.DatetimeIndex) -> np.ndarray:
    """E1 ridge forecasts of the log change, [T, S, 3], fitted on `train_dates` only. 0 where no forecast exists."""
    import json

    from app.forecast.baselines import Ridge
    from app.forecast.evaluation import usable_rows

    if tables_file not in _TABLES:
        with open(tables_file, "rb") as handle:
            _TABLES[tables_file] = pickle.load(handle)
    alphas = json.loads(Path(alphas_file).read_text())
    offsets = np.zeros((len(data.dates), len(TARGETS), 3), dtype=np.float32)
    for number, target in enumerate(TARGETS):
        table = _TABLES[tables_file][target.key]
        for lead in (1, 2, 3):
            model = Ridge(alphas[f"{target.key}|{lead}"]).fit(usable_rows(table, lead, train_dates), lead)
            predicted = model.predict_cfs(table, lead)
            delta = np.log1p(predicted) - np.log1p(table["base_cfs"].to_numpy())
            positions = data.dates.get_indexer(table.index)
            keep = positions >= 0
            offsets[positions[keep], number, lead - 1] = delta[keep]
    return offsets


def row_numbers(data: SequenceData, dates: pd.DatetimeIndex) -> np.ndarray:
    return data.dates.get_indexer(dates)


def prepare_inputs(config: NetConfig, data: SequenceData, scaler: Scaler, rows: np.ndarray):
    """Standardised tensors for `rows`, with flow channels removed when the configuration says so."""
    values = scaler.transform(data, rows)
    known = data.known[rows].astype(np.float32).copy()
    window = config.window_days
    values, known = values[:, -window:], known[:, -window:]
    for channel_number, name in enumerate(data.channels):
        if name in config.drop_channels:
            values[..., channel_number] = 0
            known[..., channel_number] = 0
    if not config.use_flow_channels:
        for channel_number, name in enumerate(data.channels):
            if name in FLOW_CHANNELS:
                values[..., channel_number] = 0
                known[..., channel_number] = 0
    return torch.tensor(values), torch.tensor(known), torch.tensor(data.day_of_year[rows])


def hide_observations(values, known, config: NetConfig, flow_columns: list[int], generator: torch.Generator):
    """Training-time hiding: random days of flow and level, and (E5) whole nodes."""
    batch, window, nodes, _ = values.shape
    values, known = values.clone(), known.clone()
    if config.hide_probability > 0 and flow_columns:
        hidden = (torch.rand(batch, window, nodes, generator=generator) < config.hide_probability)[..., None]
        for column in flow_columns:
            values[..., column] = torch.where(hidden[..., 0], 0.0, values[..., column])
            known[..., column] = torch.where(hidden[..., 0], 0.0, known[..., column])
    if config.node_dropout_probability > 0:
        dropped = (torch.rand(batch, 1, nodes, 1, generator=generator) < config.node_dropout_probability).float()
        values, known = values * (1 - dropped), known * (1 - dropped)
    return values, known


def apply_outage(values, known, nodes: tuple, channels: str, channel_names: list[str]):
    """Hide chosen nodes' observations (E5 test-time outages)."""
    values, known = values.clone(), known.clone()
    for node in nodes:
        index = NODE_IDS.index(node)
        if channels == "flows":
            for channel_number, name in enumerate(channel_names):
                if name in FLOW_CHANNELS:
                    values[:, :, index, channel_number] = 0
                    known[:, :, index, channel_number] = 0
        else:
            values[:, :, index, :] = 0
            known[:, :, index, :] = 0
    return values, known


def target_std(data: SequenceData, rows: np.ndarray) -> np.ndarray:
    """Spread of the log changes per series and lead in the training rows (to standardise the targets)."""
    with np.errstate(all="ignore"):
        std = np.nanstd(data.delta[rows], axis=0)
    return np.where(np.isfinite(std) & (std > 1e-6), std, 1.0).astype(np.float32)


def masked_mse(prediction, target, mask):
    return (((prediction - target) ** 2) * mask).sum() / mask.sum().clamp(min=1)


def train_net(data: SequenceData, config: NetConfig, train_rows: np.ndarray, seed: int, epochs: int,
              validation_rows: np.ndarray | None = None, offsets: np.ndarray | None = None):
    """Fit the network. Returns (net, scaler, delta_std, validation_curve)."""
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed)
    scaler = Scaler().fit(data, train_rows)
    delta_std = target_std(data, train_rows)
    values, known, seasonal = prepare_inputs(config, data, scaler, train_rows)
    standardised = data.delta[train_rows] / delta_std
    mask = torch.tensor(np.isfinite(standardised).astype(np.float32))
    target = torch.tensor(np.nan_to_num(standardised).astype(np.float32))
    offset_std = torch.tensor(offsets / delta_std) if offsets is not None else None
    net = ForecastNet(config, data.channels)
    optimiser = torch.optim.Adam(net.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    curve = []
    validation = None
    if validation_rows is not None:
        validation_values = prepare_inputs(config, data, scaler, validation_rows)
        validation_standardised = data.delta[validation_rows] / delta_std
        validation = (*validation_values, torch.tensor(np.nan_to_num(validation_standardised).astype(np.float32)),
                      torch.tensor(np.isfinite(validation_standardised).astype(np.float32)))
    flow_columns = net.flow_columns if config.use_flow_channels else []
    for _ in range(epochs):
        net.train()
        order = torch.randperm(len(values), generator=generator)
        for start in range(0, len(order), config.batch_size):
            batch = order[start:start + config.batch_size]
            batch_values, batch_known = hide_observations(values[batch], known[batch], config, flow_columns, generator)
            prediction = net(batch_values, batch_known, seasonal[batch])
            if offset_std is not None:
                prediction = prediction + offset_std[train_rows][batch]
            loss = masked_mse(prediction, target[batch], mask[batch])
            optimiser.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            optimiser.step()
        if validation is not None:
            net.eval()
            with torch.no_grad():
                output = net(*validation[:3])
                if offset_std is not None:
                    output = output + offset_std[validation_rows]
                curve.append(float(masked_mse(output, validation[3], validation[4])))
    return net, scaler, delta_std, curve


def predict_delta(net: ForecastNet, data: SequenceData, config: NetConfig, scaler: Scaler, delta_std: np.ndarray,
                  rows: np.ndarray, outage_nodes: tuple = (), outage_channels: str = "all",
                  offsets: np.ndarray | None = None) -> np.ndarray:
    """Predicted log changes [rows, S, 3] in natural units."""
    values, known, seasonal = prepare_inputs(config, data, scaler, rows)
    if outage_nodes:
        values, known = apply_outage(values, known, outage_nodes, outage_channels, data.channels)
    net.eval()
    with torch.no_grad():
        standardised = net(values, known, seasonal).numpy()
    delta = standardised * delta_std
    return delta + offsets[rows] if offsets is not None else delta


def forecast_rows(data: SequenceData, rows: np.ndarray, delta_hat: np.ndarray, arm: str, test_year: int,
                  seed: int) -> pd.DataFrame:
    """The forecast frame (metrics.py columns) for the rows, one line per series, lead and day with an observation."""
    parts = []
    for number, target in enumerate(TARGETS):
        for lead in (1, 2, 3):
            obs = data.obs_cfs[rows, number, lead - 1]
            base = data.base_cfs[rows, number]
            keep = np.isfinite(obs) & np.isfinite(base)
            parts.append(pd.DataFrame({
                "date": data.dates[rows][keep] + pd.Timedelta(days=lead - 1), "series": target.key, "lead": lead,
                "fold_year": test_year, "model": arm, "seed": seed, "obs": obs[keep], "base": base[keep],
                "pred": np.expm1(np.log1p(base[keep]) + delta_hat[keep, number, lead - 1]),
            }))
    return pd.concat(parts, ignore_index=True)


def run_job(job: Job):
    """One training run. Returns the forecast frame for the test year (or the validation curve when requested)."""
    torch.set_num_threads(1)
    data = load_data(job.data_file)
    config = job.config
    held_out = [job.test_year, *job.train_extra_years_out]
    train_rows = row_numbers(data, folds.train_dates(data.dates, held_out))
    train_rows = train_rows[np.isfinite(data.delta[train_rows]).any(axis=(1, 2))]
    offsets = None
    if config.use_ridge_offset:
        offsets = ridge_offsets(data, job.tables_file, job.tables_file.replace("tables.pkl", "ridge_alphas.json"),
                                data.dates[train_rows])
    if job.return_curve:
        validation_rows = row_numbers(data, data.dates[data.dates.year == job.validation_year])
        _, _, _, curve = train_net(data, config, train_rows, job.seed, config.epochs, validation_rows, offsets)
        return curve
    test_rows = row_numbers(data, data.dates[data.dates.year == job.test_year])
    net, scaler, delta_std, _ = train_net(data, config, train_rows, job.seed, job.epochs or config.epochs, None, offsets)
    delta_hat = predict_delta(net, data, config, scaler, delta_std, test_rows, job.outage_nodes, job.outage_channels,
                              offsets)
    return forecast_rows(data, test_rows, delta_hat, job.arm, job.test_year, job.seed)


def run_jobs(jobs: list[Job], workers: int = 6, label: str = "") -> list:
    """Run jobs in parallel processes; results come back in the order of the jobs."""
    started = time.perf_counter()
    results = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for number, result in enumerate(pool.map(run_job, jobs), start=1):
            results.append(result)
            if number % max(1, len(jobs) // 10) == 0:
                print(f"  {label} {number}/{len(jobs)} jobs, {time.perf_counter() - started:.0f}s", flush=True)
    return results


def save_data(data: SequenceData, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as handle:
        pickle.dump(data, handle)
    return str(path)


def select_epochs(base_config: NetConfig, test_year: int, data_file: str, seed: int = 0,
                  max_epochs: int = 60, workers: int = 6) -> int:
    """Epoch count with the lowest mean validation loss over the supplementary years (the test year stays out)."""
    jobs = [Job("select", replace(base_config, epochs=max_epochs), test_year, seed, data_file, return_curve=True,
                train_extra_years_out=(year,), validation_year=year)
            for year in folds.inner_validation_years(test_year)]
    curves = np.array(run_jobs(jobs, workers, f"epochs {test_year}"))
    mean_curve = curves.mean(axis=0)
    smooth = np.convolve(mean_curve, np.ones(3) / 3, mode="valid")
    return int(np.argmin(smooth)) + 2  # the middle of the best 3-epoch window, counted from 1
