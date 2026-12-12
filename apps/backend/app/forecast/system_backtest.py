"""N6: replay the candidate system in real time (docs/PLAN_ROUND2.md).

Every forecast uses a model fitted only on years before its test year (with the 30-day purge) and the spread of that
model's own earlier out-of-sample errors. The result is a probabilistic forecast that can be given to AgACI and scored
the same way as the E6 forecasts. A persistence forecast with spread built the same way is the reference.
"""

import numpy as np
import pandas as pd

from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.evaluation import ModelSpec, usable_rows
from app.forecast.forward_evaluation import earlier_dates, forward_choose_parameter
from app.forecast.outage import FillFirstRidge, hide_nodes
from app.forecast.probabilistic_forecast import ProbForecast
from app.forecast.tabular import LEADS

MIN_TRAIN_ROWS = 60
MIN_TEST_ROWS = 10
MIN_RESIDUALS = 40
MONSOON_MONTHS = (7, 8, 9)


def earlier_log_errors(spec: ModelSpec, table: pd.DataFrame, lead: int, test_year: int, parameter) -> pd.DataFrame:
    """Out-of-sample log errors of the model and of persistence in every earlier year that has enough earlier data."""
    parts = []
    for year in sorted(set(table.index.year)):
        if year >= test_year:
            continue
        fit_rows = usable_rows(table, lead, earlier_dates(table.index, year))
        check_rows = usable_rows(table, lead, table.index[table.index.year == year])
        if len(fit_rows) < MIN_TRAIN_ROWS or len(check_rows) < MIN_TEST_ROWS:
            continue
        predicted = spec.make(parameter).fit(fit_rows, lead).predict_cfs(check_rows, lead)
        y = np.log1p(check_rows[f"obs_h{lead}_cfs"].to_numpy())
        parts.append(pd.DataFrame({
            "monsoon": (check_rows.index + pd.Timedelta(days=lead - 1)).month.isin(MONSOON_MONTHS),
            "model_error": y - np.log1p(np.clip(predicted, 0, None)),
            "persistence_error": y - np.log1p(check_rows["base_cfs"].to_numpy())}))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["monsoon", "model_error", "persistence_error"])


def error_quantiles(errors: pd.DataFrame, column: str, monsoon: bool) -> np.ndarray | None:
    """Quantiles of the earlier errors: monsoon errors for monsoon days when there are enough, else all errors."""
    chosen = errors[errors["monsoon"]] if monsoon and errors["monsoon"].sum() >= MIN_RESIDUALS else errors
    if len(chosen) < MIN_RESIDUALS:
        return None
    return np.quantile(chosen[column].to_numpy(dtype=float), QUANTILE_LEVELS)


def forward_forecasts(spec: ModelSpec, tables: dict[str, pd.DataFrame], test_years: list[int], name: str, leads=LEADS):
    """(point forecasts, model ProbForecast, persistence-spread ProbForecast) on identical rows.

    The point frame has the columns of metrics.py plus `model` and `fold_year`."""
    metas, points, model_quantiles, reference_quantiles = [], [], [], []
    for series, table in tables.items():
        for test_year in test_years:
            for lead in leads:
                train = usable_rows(table, lead, earlier_dates(table.index, test_year))
                test = usable_rows(table, lead, table.index[table.index.year == test_year])
                if len(train) < MIN_TRAIN_ROWS or len(test) < MIN_TEST_ROWS:
                    continue
                parameter = forward_choose_parameter(spec, table, lead, test_year)
                errors = earlier_log_errors(spec, table, lead, test_year, parameter)
                predicted = np.clip(spec.make(parameter).fit(train, lead).predict_cfs(test, lead), 0, None)
                base = test["base_cfs"].to_numpy()
                target_days = test.index + pd.Timedelta(days=lead - 1)
                is_monsoon = target_days.month.isin(MONSOON_MONTHS)
                spread = {(column, flag): error_quantiles(errors, column, flag)
                          for column in ("model_error", "persistence_error") for flag in (True, False)}
                if any(value is None for value in spread.values()):
                    continue
                model_spread = np.where(is_monsoon[:, None], spread[("model_error", True)], spread[("model_error", False)])
                reference_spread = np.where(is_monsoon[:, None], spread[("persistence_error", True)], spread[("persistence_error", False)])
                keep = np.isfinite(predicted) & np.isfinite(base)
                obs = test[f"obs_h{lead}_cfs"].to_numpy()
                meta = pd.DataFrame({"date": target_days, "issue_date": test.index, "series": series, "lead": lead,
                                     "fold_year": test_year, "obs": obs, "base": base})
                metas.append(meta[keep])
                points.append(meta[keep].assign(model=name, pred=predicted[keep], parameter=str(parameter)))
                model_quantiles.append(np.expm1(np.log1p(predicted)[:, None] + model_spread)[keep])
                reference_quantiles.append(np.expm1(np.log1p(base)[:, None] + reference_spread)[keep])
    meta = pd.concat(metas, ignore_index=True)
    return (pd.concat(points, ignore_index=True), ProbForecast(name, -1, meta, np.concatenate(model_quantiles)),
            ProbForecast("persistence_spread", -1, meta, np.concatenate(reference_quantiles)))


def dark_gauge_forecasts(spec: ModelSpec, tables: dict[str, pd.DataFrame], upstream: dict[str, list[str]],
                         scenarios: dict[str, list[str]], test_years: list[int], leads=LEADS) -> pd.DataFrame:
    """Point forecasts when gauges are dark: the plain model (hidden inputs become the training mean) against fill-first.

    `scenarios` maps a scenario name to the dark node ids. The model name is "<scenario>|plain" or "<scenario>|fill_first"."""
    parts = []
    for series, table in tables.items():
        for test_year in test_years:
            for lead in leads:
                train = usable_rows(table, lead, earlier_dates(table.index, test_year))
                test = usable_rows(table, lead, table.index[table.index.year == test_year])
                if len(train) < MIN_TRAIN_ROWS or len(test) < MIN_TEST_ROWS:
                    continue
                parameter = forward_choose_parameter(spec, table, lead, test_year)
                fill_first = FillFirstRidge(parameter, make_model=spec.make).fit(train, lead)
                predictions = {"all_gauges|plain": fill_first.model.predict_cfs(test, lead)}
                for scenario, dark in scenarios.items():
                    dark = [node for node in dark if node in upstream[series]]
                    predictions[f"{scenario}|plain"] = fill_first.model.predict_cfs(hide_nodes(test, dark), lead)
                    predictions[f"{scenario}|fill_first"] = fill_first.predict_hidden(test, lead, dark)
                for model, predicted in predictions.items():
                    parts.append(pd.DataFrame({
                        "date": test.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                        "fold_year": test_year, "model": model, "obs": test[f"obs_h{lead}_cfs"].to_numpy(),
                        "pred": predicted, "base": test["base_cfs"].to_numpy()}))
    return pd.concat(parts, ignore_index=True)
