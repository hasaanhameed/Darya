"""Training jobs and baselines of E6. Jobs are independent, so they run in separate processes.

Network jobs:   `cmal`  trains the CMAL hybrid (ridge offset + GRU) by negative log-likelihood;
                `mse`   trains the E2 hybrid by squared error, then gives its point forecast (a deep-ensemble member)
                        and MC-dropout draws (dropout kept on at test time).
Quantile jobs:  LightGBM quantile regression for one series and fold, with the calibration monsoon held out.
"""

import pickle
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch

from app.forecast import folds
from app.forecast.cmal_model import QUANTILE_LEVELS, predict_cmal, train_cmal
from app.forecast.evaluation import usable_rows
from app.forecast.neural_models import NetConfig
from app.forecast.neural_training import (load_data, predict_delta, prepare_inputs, ridge_offsets, row_numbers,
                                          train_net)
from app.forecast.probabilistic_forecast import ProbForecast, from_log_changes
from app.forecast.quantile_baseline import (QuantileGradientBoosting, calibration_block, nearest_calibration_year)
from app.forecast.tabular import target_delta

MC_SAMPLES = 50


@dataclass(frozen=True)
class NetworkJob:
    kind: str                  # "cmal" or "mse"
    test_year: int
    seed: int
    config: NetConfig
    epochs: int
    data_file: str
    tables_file: str


@dataclass(frozen=True)
class EpochCurveJob:
    test_year: int
    validation_year: int
    seed: int
    config: NetConfig
    max_epochs: int
    data_file: str
    tables_file: str


@dataclass(frozen=True)
class QuantileJob:
    series: str
    test_year: int
    available_years: tuple
    tables_file: str


def training_inputs(data, tables_file: str, held_out_years: list[int]):
    train_rows = row_numbers(data, folds.train_dates(data.dates, held_out_years))
    train_rows = train_rows[np.isfinite(data.delta[train_rows]).any(axis=(1, 2))]
    offsets = ridge_offsets(data, tables_file, tables_file.replace("tables.pkl", "ridge_alphas.json"), data.dates[train_rows])
    return train_rows, offsets


def test_rows_of(data, year: int) -> np.ndarray:
    return row_numbers(data, data.dates[data.dates.year == year])


def mc_dropout_log_changes(net, data, config, scaler, delta_std, rows, offsets, samples: int, seed: int) -> np.ndarray:
    """Quantiles of `samples` forward passes with dropout switched on, [rows, S, 3, levels] (log change)."""
    values, known, seasonal = prepare_inputs(config, data, scaler, rows)
    torch.manual_seed(10_000 + seed)
    net.train()
    with torch.no_grad():
        draws = np.stack([net(values, known, seasonal).numpy() for _ in range(samples)]) * delta_std + offsets[rows]
    return np.moveaxis(np.quantile(draws, QUANTILE_LEVELS, axis=0), 0, -1)


def run_network_job(job: NetworkJob) -> dict:
    torch.set_num_threads(1)
    data = load_data(job.data_file)
    train_rows, offsets = training_inputs(data, job.tables_file, [job.test_year])
    test_rows = test_rows_of(data, job.test_year)
    result = {"kind": job.kind, "test_year": job.test_year, "seed": job.seed}
    if job.kind == "cmal":
        net, scaler, delta_std, _ = train_cmal(data, job.config, train_rows, job.seed, job.epochs, offsets)
        result["parameters"] = predict_cmal(net, data, job.config, scaler, delta_std, test_rows, offsets)
    else:
        net, scaler, delta_std, _ = train_net(data, job.config, train_rows, job.seed, job.epochs, None, offsets)
        result["point"] = predict_delta(net, data, job.config, scaler, delta_std, test_rows, offsets=offsets)
        result["mc_quantiles"] = mc_dropout_log_changes(net, data, job.config, scaler, delta_std, test_rows, offsets,
                                                        MC_SAMPLES, job.seed)
    return result


def run_epoch_curve_job(job: EpochCurveJob) -> list[float]:
    """Validation NLL after each epoch, training without the test year and the validation year."""
    torch.set_num_threads(1)
    data = load_data(job.data_file)
    train_rows, offsets = training_inputs(data, job.tables_file, [job.test_year, job.validation_year])
    validation_rows = test_rows_of(data, job.validation_year)
    return train_cmal(data, job.config, train_rows, job.seed, job.max_epochs, offsets, validation_rows)[3]


def log_change_forecast(data, year: int, quantiles: np.ndarray, model: str, seed: int) -> ProbForecast:
    return from_log_changes(data, test_rows_of(data, year), quantiles, model, seed, year)


def table_forecast(table: pd.DataFrame, series: str, rows_by_lead: dict, delta_quantiles: dict, year: int,
                   model: str) -> ProbForecast:
    """A ProbForecast from E1-table rows (one entry per lead): used by the quantile and reference baselines."""
    metas, parts = [], []
    for lead, rows in rows_by_lead.items():
        issue = rows.index
        metas.append(pd.DataFrame({"date": issue + pd.Timedelta(days=lead - 1), "issue_date": issue, "series": series,
                                   "lead": lead, "fold_year": year, "obs": rows[f"obs_h{lead}_cfs"].to_numpy(),
                                   "base": rows["base_cfs"].to_numpy()}))
        parts.append(np.expm1(np.log1p(rows["base_cfs"].to_numpy())[:, None] + delta_quantiles[lead]))
    return ProbForecast(model, -1, pd.concat(metas, ignore_index=True), np.concatenate(parts))


def run_quantile_job(job: QuantileJob) -> tuple[ProbForecast, ProbForecast]:
    """(test forecast, calibration forecast) of LightGBM quantile regression for one series and fold."""
    tables = pickle.load(open(job.tables_file, "rb"))
    table = tables[job.series]
    calibration_year = nearest_calibration_year(job.test_year, list(job.available_years))
    block_start, block_end = calibration_block(calibration_year)
    fit_days = folds.train_dates(table.index, [job.test_year])
    fit_days = fit_days[(fit_days < block_start) | (fit_days > block_end)]
    test_days = table.index[table.index.year == job.test_year]
    calibration_days = table.index[(table.index >= pd.Timestamp(calibration_year, 7, 1))
                                   & (table.index <= pd.Timestamp(calibration_year, 9, 30))]
    test_rows, test_quantiles, calibration_rows, calibration_quantiles = {}, {}, {}, {}
    for lead in (1, 2, 3):
        fit_rows = usable_rows(table, lead, fit_days)
        model = QuantileGradientBoosting().fit(fit_rows, lead)
        test_rows[lead] = usable_rows(table, lead, test_days)
        calibration_rows[lead] = usable_rows(table, lead, calibration_days)
        test_quantiles[lead] = model.predict_delta_quantiles(test_rows[lead])
        calibration_quantiles[lead] = model.predict_delta_quantiles(calibration_rows[lead])
    return (table_forecast(table, job.series, test_rows, test_quantiles, job.test_year, "quantile_regression"),
            table_forecast(table, job.series, calibration_rows, calibration_quantiles, job.test_year, "quantile_regression"))


def persistence_spread_forecast(table: pd.DataFrame, series: str, year: int) -> ProbForecast:
    """Reference: persistence with the spread of the training years' log changes (a climatological spread)."""
    train_days = folds.train_dates(table.index, [year])
    test_days = table.index[table.index.year == year]
    rows_by_lead, quantiles = {}, {}
    for lead in (1, 2, 3):
        changes = target_delta(usable_rows(table, lead, train_days), lead).to_numpy()
        rows_by_lead[lead] = usable_rows(table, lead, test_days)
        quantiles[lead] = np.tile(np.quantile(changes, QUANTILE_LEVELS), (len(rows_by_lead[lead]), 1))
    return table_forecast(table, series, rows_by_lead, quantiles, year, "persistence_climatological_spread")


def run_in_processes(function, jobs: list, workers: int, label: str) -> list:
    results = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for number, result in enumerate(pool.map(function, jobs), start=1):
            results.append(result)
            if number % max(1, len(jobs) // 5) == 0:
                print(f"  {label}: {number}/{len(jobs)} jobs", flush=True)
    return results


