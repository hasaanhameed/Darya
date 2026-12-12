"""E11: score GloFAS reanalysis against measured flows through the same harness (plan E11).

IMPORTANT. GloFAS reanalysis for day d is known only 5 days later (data_availability.csv). The variants
`glofas_raw`, `glofas_bias_corrected` and `glofas_anchored` read GloFAS for the target day itself, so they
use data NOT available at issue time. They are an upper bound for what GloFAS reanalysis can do, and
every table and figure labels them `_not_asof`.

The as-of-legal variant, `legal_glofas_lag5_bias_corrected`, reads GloFAS only through
`AsOfView.lagged(k)` with k >= 5. (The legal ridge with GloFAS features is built by tabular.build_table.)

All flows are in cfs. GloFAS is converted from m3/s at the boundary, in `glofas_cfs`.
"""

import numpy as np
import pandas as pd

from app.forecast import folds
from app.forecast.evaluation import usable_rows
from app.forecast.panel import AsOfView
from app.forecast.targets import TARGET_BY_KEY
from app.forecast.tabular import LEADS

CFS_PER_M3S = 35.3147
LEGAL_GLOFAS_LAG_DAYS = 5
NOT_ASOF = "_not_asof"
MODEL_RAW = "glofas_raw" + NOT_ASOF
MODEL_BIAS_CORRECTED = "glofas_bias_corrected" + NOT_ASOF
MODEL_ANCHORED = "glofas_anchored" + NOT_ASOF
MODEL_LEGAL = "legal_glofas_lag5_bias_corrected"
MODEL_LEGAL_RIDGE = "legal_ridge_with_glofas_lag5_6"
NOT_ASOF_MODELS = [MODEL_RAW, MODEL_BIAS_CORRECTED, MODEL_ANCHORED]


def glofas_cfs(view: AsOfView) -> pd.DataFrame:
    """GloFAS discharge in cfs, one column per node, indexed by the day it covers (NOT as-of safe)."""
    return view.observed * CFS_PER_M3S


def fit_log_line(glofas_cfs_values: np.ndarray, measured_cfs: np.ndarray) -> tuple[float, float]:
    """(intercept, slope) of log1p(measured) on log1p(GloFAS). The slope is kept at 0 or above, so the map is monotone."""
    x, y = np.log1p(glofas_cfs_values), np.log1p(measured_cfs)
    slope = max(float(np.cov(x, y, ddof=0)[0, 1] / np.var(x)), 0.0)
    return float(y.mean() - slope * x.mean()), slope


def apply_log_line(line: tuple[float, float], glofas_cfs_values: np.ndarray) -> np.ndarray:
    intercept, slope = line
    return np.expm1(intercept + slope * np.log1p(glofas_cfs_values))


def anchored_forecast(base_cfs: np.ndarray, glofas_last_cfs: np.ndarray, glofas_target_cfs: np.ndarray) -> np.ndarray:
    """Last measured value plus the GloFAS change from the last GloFAS day to the target day (cfs, not below 0)."""
    return np.maximum(base_cfs + (glofas_target_cfs - glofas_last_cfs), 0.0)


def at_days(series: pd.Series, days: pd.DatetimeIndex) -> np.ndarray:
    return series.reindex(days).to_numpy()


def benchmark_frame(tables: dict[str, pd.DataFrame], glofas: pd.DataFrame, legal_lag5: pd.DataFrame,
                    test_years: list[int], leads=LEADS) -> pd.DataFrame:
    """Forecast frame (same columns as evaluation.forecast_frame) for the four GloFAS variants.

    `glofas` is the not-as-of daily table in cfs; `legal_lag5` is `view.lagged(5)` (rows are issue days)
    in m3/s, converted here. The bias line is fitted per series, lead and fold on training rows only.
    Rows are the same as evaluation.forecast_frame keeps, and rows where any GloFAS input is empty are dropped.
    """
    parts = []
    for series, table in tables.items():
        node = TARGET_BY_KEY[series].node_id
        glofas_node = glofas[node]
        legal_node = legal_lag5[node] * CFS_PER_M3S
        for test_year in test_years:
            train_days = folds.train_dates(table.index, [test_year])
            test_days = table.index[table.index.year == test_year]
            for lead in leads:
                train_rows = usable_rows(table, lead, train_days)
                test_rows = usable_rows(table, lead, test_days)
                if len(train_rows) < 60 or len(test_rows) < 10:
                    continue
                inputs = {}
                for name, rows in (("train", train_rows), ("test", test_rows)):
                    target_days = rows.index + pd.Timedelta(days=lead - 1)
                    inputs[name] = {
                        "target": at_days(glofas_node, target_days),
                        "last": at_days(glofas_node, rows.index - pd.Timedelta(days=1)),
                        "legal": at_days(legal_node, rows.index),
                    }
                predictions = {}
                raw = inputs["test"]["target"]
                predictions[MODEL_RAW] = raw
                for model, key in ((MODEL_BIAS_CORRECTED, "target"), (MODEL_LEGAL, "legal")):
                    usable = ~np.isnan(inputs["train"][key])
                    line = fit_log_line(inputs["train"][key][usable], train_rows[f"obs_h{lead}_cfs"].to_numpy()[usable])
                    predictions[model] = apply_log_line(line, inputs["test"][key])
                predictions[MODEL_ANCHORED] = anchored_forecast(
                    test_rows["base_cfs"].to_numpy(), inputs["test"]["last"], raw)
                for model, prediction in predictions.items():
                    parts.append(pd.DataFrame({
                        "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                        "fold_year": test_year, "model": model, "parameter": "None",
                        "obs": test_rows[f"obs_h{lead}_cfs"].to_numpy(), "pred": prediction,
                        "base": test_rows["base_cfs"].to_numpy()}).dropna(subset=["pred"]))
    return pd.concat(parts, ignore_index=True)


def on_identical_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep only (series, lead, fold_year, date) rows that every model in `frame` forecast."""
    keys = ["series", "lead", "fold_year", "date"]
    model_count = frame["model"].nunique()
    counts = frame.groupby(keys)["model"].transform("nunique")
    return frame[counts == model_count].reset_index(drop=True)


def monsoon_peak_ratios(measured: pd.DataFrame, glofas: pd.DataFrame, years: list[int], series_nodes: dict[str, tuple[str, str]],
                        tolerance_days: int = 2) -> pd.DataFrame:
    """Monsoon (Jul-Sep) peak of GloFAS over the measured peak, per series and year.

    `measured` maps variable name to a day-by-node table (cfs); `series_nodes` maps series key to
    (variable, node). GloFAS peak is the highest value within +-tolerance_days of the measured peak day
    and also over the whole monsoon.
    """
    rows = []
    for series, (variable, node) in series_nodes.items():
        for year in years:
            observed = measured[variable][node]
            observed = observed[(observed.index.year == year) & observed.index.month.isin(folds.MONSOON_MONTHS)].dropna()
            if len(observed) < 20:
                continue
            peak_day = observed.idxmax()
            window = glofas[node].loc[peak_day - pd.Timedelta(days=tolerance_days): peak_day + pd.Timedelta(days=tolerance_days)]
            monsoon = glofas[node][(glofas.index.year == year) & glofas.index.month.isin(folds.MONSOON_MONTHS)]
            rows.append({"series": series, "year": year, "measured_peak_day": peak_day.date(),
                         "measured_peak_cfs": observed.max(), "glofas_peak_near_day_cfs": window.max(),
                         "glofas_monsoon_peak_cfs": monsoon.max(),
                         "ratio_near_peak_day": window.max() / observed.max(),
                         "ratio_monsoon_peak": monsoon.max() / observed.max()})
    return pd.DataFrame(rows)
