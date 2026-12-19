"""Run R7: HBV-type model with ensemble streamflow prediction. From apps/backend: python -m scripts.run_experiment_r7

Per test year and headwater catchment: calibrate on gauge flows before the year (30-day purge), then forecast every issue
day from mid-2021 on with ESP. Forecasts and parameters go to experiments/runs/R7/. Pass rule: docs/PLAN_ROUND6.md.
"""

import json
import os
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec
from app.forecast.forward_evaluation import forward_frame
from app.forecast.hbv_model import CATCHMENTS, CFS_PER_MM_KM2, calibrate, catchment_weather, esp_log_change, kge, simulate
from app.forecast.preregistered_bar import in_window
from app.forecast.round6_scoring import baseline_frame, cached, headline_table, load_tables, score

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "R7.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "R7"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "R7"
YEARS, LEADS, GRID = CONFIG["folds"]["test_years"], tuple(CONFIG["leads"]["all"]), CONFIG["ridge"]["alpha_grid"]
SERIES = CONFIG["catchment_of_series"]
FIRST_ISSUE_DAY = "2021-07-01"            # one year before the gauges start, so the placebo (a year earlier) exists


def point_elevations() -> dict[str, float]:
    folder = REPO_ROOT / CONFIG["dataset"]["weather_raw"]
    return {path.stem.split("_", 1)[1].rsplit("_", 1)[0]: json.loads(path.read_text())["elevation"]
            for path in folder.glob("era5seamless_*_2024.json")}


def observed_flow(table: pd.DataFrame) -> pd.Series:
    """Gauge flow by day: a row's base_cfs is the flow of the day before it."""
    return pd.Series(table["base_cfs"].to_numpy(), index=table.index - pd.Timedelta(days=1)).dropna()


def hbv_columns(weather: dict, tables: dict) -> tuple[pd.DataFrame, list[dict]]:
    """ESP log changes for every series, test year, issue day and lead, and a line of calibration notes per fit."""
    parts, notes = [], []
    for series, catchment_name in SERIES.items():
        catchment, forcing = CATCHMENTS[catchment_name], weather[catchment_name]
        flow = observed_flow(tables[series])
        for year in YEARS:
            fit_end = pd.Timestamp(f"{year}-01-01") - pd.Timedelta(days=CONFIG["folds"]["purge_days"])
            fit = flow[flow.index < fit_end]
            parameters, fit_kge = calibrate(forcing.loc[:fit_end], fit, catchment)
            runoff, _, _ = simulate(forcing["sea_level_c"].to_numpy(), forcing["precip_mm"].to_numpy(), parameters[None, :], catchment)
            simulated = pd.Series(runoff[:, 0] * catchment.area_km2 * CFS_PER_MM_KM2, index=forcing.index)
            test = flow[flow.index.year == year]
            notes.append({"series": series, "fold_year": year, "fit_kge": round(fit_kge, 3),
                          "test_year_kge": round(float(kge(simulated.loc[test.index].to_numpy()[:, None], test.to_numpy())[0]), 3),
                          "parameters": [round(float(p), 4) for p in parameters]})
            print(notes[-1], flush=True)
            issue_days = forcing.index[(forcing.index >= FIRST_ISSUE_DAY) & (forcing.index <= tables[series].index.max())]
            column = esp_log_change(forcing, parameters, catchment, issue_days, LEADS)
            parts.append(column.assign(series=series, fold_year=year))
    return pd.concat(parts, ignore_index=True), notes


def with_column(table: pd.DataFrame, column: pd.Series) -> pd.DataFrame:
    return table.assign(hbv_change=column.reindex(table.index).to_numpy())


def ridge_with_hbv(tables: dict, columns: pd.DataFrame, placebo: bool) -> pd.DataFrame:
    parts = []
    for year in YEARS:
        for lead in LEADS:
            augmented = {}
            for series in SERIES:
                part = columns[(columns["series"] == series) & (columns["fold_year"] == year) & (columns["lead"] == lead)]
                column = part.set_index("issue_day")["hbv_change"]
                if placebo:
                    column.index = column.index + pd.Timedelta(days=365)   # the value from the same day a year earlier
                augmented[series] = with_column(tables[series], column)
            parts.append(forward_frame(ModelSpec("ridge_hbv", lambda a: Ridge(a), GRID), augmented, [year], (lead,)))
    return pd.concat(parts, ignore_index=True)


def hbv_alone(tables: dict, columns: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for (series, year, lead), part in columns.groupby(["series", "fold_year", "lead"]):
        table = tables[series]
        rows = table[(table.index.year == year) & table[f"obs_h{lead}_cfs"].notna()]
        change = part.set_index("issue_day")["hbv_change"].reindex(rows.index)
        parts.append(pd.DataFrame({"date": rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                                   "fold_year": year, "obs": rows[f"obs_h{lead}_cfs"].to_numpy(),
                                   "pred": rows["base_cfs"].to_numpy() * np.exp(change.to_numpy()),
                                   "base": rows["base_cfs"].to_numpy()}))
    return pd.concat(parts, ignore_index=True)


def persistence_nse(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame[in_window(frame["date"], CONFIG["bar"]["window"])]
    return frame.groupby(["series", "lead", "fold_year"]).apply(
        lambda f: 1 - ((f["obs"] - f["pred"]) ** 2).sum() / ((f["obs"] - f["base"]) ** 2).sum()).rename("persistence_nse").reset_index()


def main() -> None:
    started = time.perf_counter()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tables, _ = load_tables(REPO_ROOT / CONFIG["dataset"]["file"], tuple(CONFIG["leads"]["long"]))
    tables = {series: tables[series] for series in SERIES}
    daily = pd.read_csv(REPO_ROOT / CONFIG["dataset"]["weather"])
    elevations = point_elevations()
    weather = {name: catchment_weather(daily, elevations, name) for name in CATCHMENTS}
    notes_path = RUN_DIR / "calibration.json"

    def make_columns():
        columns, notes = hbv_columns(weather, tables)
        notes_path.write_text(json.dumps(notes, indent=1))
        return columns.rename(columns={"issue_day": "date"})

    columns = cached(RUN_DIR / "hbv_columns.csv.gz", make_columns).rename(columns={"date": "issue_day"})
    frames = {
        "baseline": cached(RUN_DIR / "forecasts_baseline.csv.gz", lambda: baseline_frame(tables, YEARS, LEADS, GRID)),
        "ridge_plus_hbv": cached(RUN_DIR / "forecasts_ridge_plus_hbv.csv.gz", lambda: ridge_with_hbv(tables, columns, False)),
        "ridge_plus_hbv_placebo": cached(RUN_DIR / "forecasts_ridge_plus_hbv_placebo.csv.gz", lambda: ridge_with_hbv(tables, columns, True)),
        "hbv_esp": cached(RUN_DIR / "forecasts_hbv_esp.csv.gz", lambda: hbv_alone(tables, columns)),
    }
    differences, verdict = score(frames, CONFIG)
    differences.to_csv(REPORT_DIR / "paired_differences.csv", index=False)
    verdict.to_csv(REPORT_DIR / "verdict.csv", index=False)
    skill = pd.concat([persistence_nse(frames[name]).assign(variant=name) for name in frames], ignore_index=True)
    skill.to_csv(REPORT_DIR / "persistence_nse.csv", index=False)
    if notes_path.exists():
        (REPORT_DIR / "calibration.json").write_text(notes_path.read_text())
    print(verdict.to_string())
    print(headline_table(differences, CONFIG))
    print(skill.pivot_table(index=["series", "lead"], columns=["variant", "fold_year"], values="persistence_nse").round(2).to_string())
    print(f"R7 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
