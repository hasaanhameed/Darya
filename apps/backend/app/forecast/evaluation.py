"""Run a model over the cross-validation folds and score it (plan 2.1, 2.5; ADR-033).

`forecast_frame` produces one table of forecasts: the columns of metrics.py plus `model`, `fold_year`.
Hyperparameters are chosen inside each fold on the supplementary years only (folds.inner_validation_years).
"""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.forecast import folds, metrics
from app.forecast.reference_tables import read_ffc_thresholds
from app.forecast.tabular import LEADS


@dataclass
class ModelSpec:
    name: str
    make: Callable[[object], object]          # parameter -> unfitted model
    grid: list = field(default_factory=lambda: [None])


def usable_rows(table: pd.DataFrame, lead: int, dates: pd.DatetimeIndex) -> pd.DataFrame:
    rows = table.loc[table.index.intersection(dates)]
    return rows[rows[f"obs_h{lead}_cfs"].notna()]


def choose_parameter(spec: ModelSpec, table: pd.DataFrame, lead: int, test_year: int):
    """The grid value with the lowest SSE ratio against persistence on the inner validation years."""
    if len(spec.grid) == 1:
        return spec.grid[0]
    mean_loss = {}
    for parameter in spec.grid:
        losses = []
        for validation_year in folds.inner_validation_years(test_year):
            fit_rows = usable_rows(table, lead, folds.train_dates(table.index, [test_year, validation_year]))
            check_rows = usable_rows(table, lead, table.index[table.index.year == validation_year])
            if len(fit_rows) < 30 or len(check_rows) < 10:
                continue
            model = spec.make(parameter).fit(fit_rows, lead)
            observed = check_rows[f"obs_h{lead}_cfs"].to_numpy()
            error = np.sum((observed - model.predict_cfs(check_rows, lead)) ** 2)
            reference = np.sum((observed - check_rows["base_cfs"].to_numpy()) ** 2)
            losses.append(error / reference)
        mean_loss[parameter] = np.mean(losses) if losses else np.inf
    return min(mean_loss, key=mean_loss.get)


def forecast_frame(spec: ModelSpec, tables: dict[str, pd.DataFrame], test_years: list[int],
                   leads=LEADS) -> pd.DataFrame:
    """Forecasts for every target series, test year and lead, with the model fitted on the other years only."""
    parts = []
    for series, table in tables.items():
        for test_year in test_years:
            train_days = folds.train_dates(table.index, [test_year])
            test_days = table.index[table.index.year == test_year]
            for lead in leads:
                train_rows = usable_rows(table, lead, train_days)
                test_rows = usable_rows(table, lead, test_days)
                if len(train_rows) < 60 or len(test_rows) < 10:
                    continue
                parameter = choose_parameter(spec, table, lead, test_year)
                model = spec.make(parameter).fit(train_rows, lead)
                parts.append(pd.DataFrame({
                    "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                    "fold_year": test_year, "model": spec.name, "parameter": str(parameter),
                    "obs": test_rows[f"obs_h{lead}_cfs"].to_numpy(), "pred": model.predict_cfs(test_rows, lead),
                    "base": test_rows["base_cfs"].to_numpy(),
                }))
    return pd.concat(parts, ignore_index=True)


def in_period(frame: pd.DataFrame, period: str) -> pd.DataFrame:
    if period == "monsoon":
        return frame[frame["date"].dt.month.isin(folds.MONSOON_MONTHS)]
    return frame


def score_frame(frame: pd.DataFrame, groups: dict[str, str]) -> pd.DataFrame:
    """One row of scores per model, series, lead, fold year and period (monsoon, all)."""
    rows = []
    keys = ["model", "series", "lead", "fold_year"]
    for period in ("monsoon", "all"):
        for key, block in in_period(frame, period).groupby(keys):
            rows.append({**dict(zip(keys, key)), "period": period, "group": groups[key[1]],
                         **metrics.score_block(block)})
    return pd.DataFrame(rows)


def summarise_by_group(scores: pd.DataFrame) -> pd.DataFrame:
    """Mean persistence-NSE over the series of each group, per model, lead, fold year and period."""
    return (scores.groupby(["model", "group", "lead", "fold_year", "period"])
            .agg(pnse=("pnse", "mean"), series=("series", "nunique"), n=("n", "sum")).reset_index())


def category_table(frame: pd.DataFrame, series_to_node: dict[str, str], category: str = "low") -> pd.DataFrame:
    """POD, FAR and CSI at one FFC category, for outflow series (the thresholds apply to outflow)."""
    thresholds = read_ffc_thresholds().set_index("node_id")
    rows = []
    for (model, series, lead, fold_year), block in frame.groupby(["model", "series", "lead", "fold_year"]):
        if not series.endswith("_outflow"):
            continue
        threshold = thresholds.loc[series_to_node[series], f"{category}_cfs"]
        daily = block.set_index("date").sort_index()
        rows.append({"model": model, "series": series, "lead": lead, "fold_year": fold_year, "category": category,
                     "threshold_cfs": threshold, **metrics.categorical_scores(daily["obs"], daily["pred"], threshold)})
    return pd.DataFrame(rows)
