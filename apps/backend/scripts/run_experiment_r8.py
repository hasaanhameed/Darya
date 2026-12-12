"""Run R8: an LSTM pretrained on GloFAS flow and fine-tuned on the gauges. From apps/backend: python -m scripts.run_experiment_r8

Forecasts go to experiments/runs/R8/. Pass rule: docs/PLAN_ROUND6.md, amendment 2.
"""

import copy
import os
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from app.forecast.hbv_model import CATCHMENTS, catchment_weather
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score
from app.forecast.transfer_lstm import FlowLSTM, predict, samples, train
from scripts.run_experiment_r7 import observed_flow, persistence_nse, point_elevations

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R8.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R8"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R8"
YEARS, LEADS, GRID = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"]), CONFIG["ridge"]["alpha_grid"]
NET = CONFIG["network"]
CFS_PER_M3S = 35.3147


def weather_of(weather: dict, catchments: list[str]) -> pd.DataFrame:
    return sum(weather[name] for name in catchments) / len(catchments)


def training_set(flows: dict, weathers: dict, first_day: str, fit_end: pd.Timestamp, scale) -> tuple[np.ndarray, np.ndarray, dict]:
    """Stacked samples of several series whose targets all fall before `fit_end`, and each series' mean log flow."""
    xs, ys, means = [], [], {}
    for name, flow in flows.items():
        known = flow[flow.index < fit_end]
        means[name] = float(np.log1p(known).mean())
        days = pd.date_range(first_day, fit_end - pd.Timedelta(days=max(LEADS)))
        x, y = samples(known, weathers[name], days, LEADS, means[name], scale)
        xs.append(x)
        ys.append(y)
    return np.concatenate(xs), np.concatenate(ys), means


def forecast_frame(models: list, tables: dict, weathers: dict, means: dict, year: int, scale) -> pd.DataFrame:
    parts = []
    for series, table in tables.items():
        rows = table[table.index.year == year]
        x, _ = samples(observed_flow(table), weathers[series], rows.index, LEADS, means[series], scale)
        change = predict(models, x)
        for i, lead in enumerate(LEADS):
            known = rows[f"obs_h{lead}_cfs"].notna().to_numpy()
            pred = rows["base_cfs"].to_numpy() * np.exp(np.nan_to_num(change[:, i]))    # persistence where inputs have a gap
            parts.append(pd.DataFrame({"date": rows.index[known] + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                                       "fold_year": year, "obs": rows[f"obs_h{lead}_cfs"].to_numpy()[known],
                                       "pred": pred[known], "base": rows["base_cfs"].to_numpy()[known]}))
    return pd.concat(parts, ignore_index=True)


def all_variants(tables: dict, glofas: pd.DataFrame, weather: dict) -> dict[str, pd.DataFrame]:
    node_weather = {node: weather_of(weather, catchments) for node, catchments in CONFIG["pretrain_nodes"].items()}
    gauge_weather = {series: node_weather[node] for series, node in CONFIG["gauge_series"].items()}
    frames = {"pretrained_finetuned": [], "pretrained_only": [], "scratch": []}
    for year in YEARS:
        fit_end = pd.Timestamp(f"{year}-01-01") - pd.Timedelta(days=CONFIG["folds"]["purge_days"])
        known_weather = pd.concat(list(node_weather.values()))
        known_weather = known_weather[known_weather.index < fit_end]
        scale = (known_weather[["sea_level_c", "precip_mm"]].mean().to_numpy(), known_weather[["sea_level_c", "precip_mm"]].std().to_numpy())
        glofas_flows = {node: glofas[node].dropna() * CFS_PER_M3S for node in CONFIG["pretrain_nodes"]}
        x_pre, y_pre, _ = training_set(glofas_flows, node_weather, CONFIG["folds"]["pretrain_first_day"], fit_end, scale)
        gauge_flows = {series: observed_flow(tables[series]) for series in tables}
        x_gauge, y_gauge, means = training_set(gauge_flows, gauge_weather, CONFIG["folds"]["gauge_first_issue_day"], fit_end, scale)
        print(year, "pretraining samples", len(x_pre), "gauge samples", int((~np.isnan(x_gauge).any(axis=(1, 2))).sum()), flush=True)
        pretrained, finetuned, scratch = [], [], []
        for seed in range(NET["seeds"]):
            torch.manual_seed(seed)
            base = train(FlowLSTM(), x_pre, y_pre, NET["pretrain_epochs"], NET["pretrain_learning_rate"], seed)
            pretrained.append(base)
            finetuned.append(train(copy.deepcopy(base), x_gauge, y_gauge, NET["finetune_epochs"], NET["finetune_learning_rate"], seed))
            torch.manual_seed(seed)
            scratch.append(train(FlowLSTM(), x_gauge, y_gauge, NET["scratch_epochs"], NET["scratch_learning_rate"], seed))
        for name, models in [("pretrained_finetuned", finetuned), ("pretrained_only", pretrained), ("scratch", scratch)]:
            frames[name].append(forecast_frame(models, tables, gauge_weather, means, year, scale))
    return {name: pd.concat(parts, ignore_index=True) for name, parts in frames.items()}


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, panel = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    tables = {series: tables[series] for series in CONFIG["gauge_series"]}
    daily = pd.read_csv(REPO_ROOT / CONFIG["dataset"]["weather"])
    elevations = point_elevations()
    weather = {name: catchment_weather(daily, elevations, name) for name in CATCHMENTS}
    paths = {name: RUN_DIR / f"forecasts_{name}.csv.gz" for name in ("pretrained_finetuned", "pretrained_only", "scratch")}
    if not all(path.exists() for path in paths.values()):
        for name, frame in all_variants(tables, panel["discharge_m3s"], weather).items():
            frame.to_csv(paths[name], index=False)
    frames = {"baseline": cached(RUN_DIR / "forecasts_baseline.csv.gz", lambda: baseline_frame(tables, YEARS, LEADS, GRID))}
    frames |= {name: pd.read_csv(path, parse_dates=["date"]) for name, path in paths.items()}
    differences, verdict = score(frames, CONFIG)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdict.to_csv(REPORT_DIR / "verdict.csv", index=False)
    skill = pd.concat([persistence_nse(frames[name]).assign(variant=name) for name in frames], ignore_index=True)
    skill.to_csv(REPORT_DIR / "persistence_nse.csv", index=False)
    print(verdict.to_string())
    print(headline_table(differences, CONFIG))
    print(skill.pivot_table(index=["series", "lead"], columns=["variant", "fold_year"], values="persistence_nse").round(2).to_string())
    print(f"R8 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
