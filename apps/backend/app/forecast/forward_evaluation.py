"""N3: strict forward-in-time evaluation (docs/EXPERIMENTS_PLAN.md, next experiments).

The cross-validation of ADR-033 trains on years after the test year. Here a model is fitted only on years
before the test year (with the same 30-day purge), as it would be in real time. The ridge penalty is chosen
the same way: on supplementary validation years that come before the test year, fitting on years before those.
"""

import numpy as np
import pandas as pd

from app.forecast import folds
from app.forecast.evaluation import ModelSpec, usable_rows
from app.forecast.tabular import LEADS

DEFAULT_PARAMETER = 1000.0          # used when no earlier validation year has enough rows


def earlier_dates(issue_dates: pd.DatetimeIndex, before_year: int, purge_days: int = folds.PURGE_DAYS) -> pd.DatetimeIndex:
    """Issue dates in years before `before_year`, ending `purge_days` before it starts."""
    last_allowed = pd.Timestamp(before_year, 1, 1) - pd.Timedelta(days=purge_days + 1)
    return issue_dates[issue_dates <= last_allowed]


def forward_choose_parameter(spec: ModelSpec, table: pd.DataFrame, lead: int, test_year: int):
    """The grid value with the lowest SSE ratio against persistence on earlier supplementary years."""
    if len(spec.grid) == 1:
        return spec.grid[0]
    mean_loss = {}
    for parameter in spec.grid:
        losses = []
        for validation_year in [y for y in folds.SUPPLEMENTARY_YEARS if y < test_year]:
            fit_rows = usable_rows(table, lead, earlier_dates(table.index, validation_year))
            check_rows = usable_rows(table, lead, table.index[table.index.year == validation_year])
            if len(fit_rows) < 60 or len(check_rows) < 10:
                continue
            model = spec.make(parameter).fit(fit_rows, lead)
            observed = check_rows[f"obs_h{lead}_cfs"].to_numpy()
            error = np.sum((observed - model.predict_cfs(check_rows, lead)) ** 2)
            reference = np.sum((observed - check_rows["base_cfs"].to_numpy()) ** 2)
            losses.append(error / reference)
        if losses:
            mean_loss[parameter] = np.mean(losses)
    if not mean_loss:
        return DEFAULT_PARAMETER if DEFAULT_PARAMETER in spec.grid else spec.grid[len(spec.grid) // 2]
    return min(mean_loss, key=mean_loss.get)


def forward_frame(spec: ModelSpec, tables: dict[str, pd.DataFrame], test_years: list[int], leads=LEADS) -> pd.DataFrame:
    """Forecasts with the model fitted on earlier years only. Same columns as evaluation.forecast_frame."""
    parts = []
    for series, table in tables.items():
        for test_year in test_years:
            train_rows_days = earlier_dates(table.index, test_year)
            test_days = table.index[table.index.year == test_year]
            for lead in leads:
                train_rows = usable_rows(table, lead, train_rows_days)
                test_rows = usable_rows(table, lead, test_days)
                if len(train_rows) < 60 or len(test_rows) < 10:
                    continue
                parameter = forward_choose_parameter(spec, table, lead, test_year)
                model = spec.make(parameter).fit(train_rows, lead)
                parts.append(pd.DataFrame({
                    "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                    "fold_year": test_year, "model": spec.name, "parameter": str(parameter),
                    "train_rows": len(train_rows),
                    "obs": test_rows[f"obs_h{lead}_cfs"].to_numpy(), "pred": model.predict_cfs(test_rows, lead),
                    "base": test_rows["base_cfs"].to_numpy(),
                }))
    return pd.concat(parts, ignore_index=True)
