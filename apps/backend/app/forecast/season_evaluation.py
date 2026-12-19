"""Leave-one-flood-season-out evaluation, for records that only cover the flood season (the FFC runs, R5F).

The ADR-033 folds hold out a calendar year and tune on 2023/2024/2026, which FFC mostly does not cover. Here each
season is held out in turn, and the parameter is chosen on the other seasons only: each is held out once more, and the
grid value with the lowest mean SSE ratio against persistence wins. Seasons are months apart, so no purge is needed.
"""

import numpy as np
import pandas as pd

from app.forecast.evaluation import ModelSpec, usable_rows


def season_days(index: pd.DatetimeIndex, seasons: list[int]) -> pd.DatetimeIndex:
    return index[index.year.isin(seasons)]


def choose_parameter(spec: ModelSpec, table: pd.DataFrame, lead: int, seasons: list[int]):
    """The grid value with the lowest mean SSE ratio against persistence, each of `seasons` held out in turn."""
    if len(spec.grid) == 1:
        return spec.grid[0]
    mean_loss = {}
    for parameter in spec.grid:
        losses = []
        for check_season in seasons:
            fit_rows = usable_rows(table, lead, season_days(table.index, [s for s in seasons if s != check_season]))
            check_rows = usable_rows(table, lead, season_days(table.index, [check_season]))
            if len(fit_rows) < 30 or len(check_rows) < 10:
                continue
            observed = check_rows[f"obs_h{lead}_cfs"].to_numpy()
            error = np.sum((observed - spec.make(parameter).fit(fit_rows, lead).predict_cfs(check_rows, lead)) ** 2)
            reference = np.sum((observed - check_rows["base_cfs"].to_numpy()) ** 2)
            if reference > 0:
                losses.append(error / reference)
        mean_loss[parameter] = np.mean(losses) if losses else np.inf
    return min(mean_loss, key=mean_loss.get)


def season_frame(spec: ModelSpec, tables: dict[str, pd.DataFrame], seasons: list[int], leads: list[int]) -> pd.DataFrame:
    """Forecasts for every series, held-out season and lead; the same columns as evaluation.forecast_frame."""
    parts = []
    for series, table in tables.items():
        for test_season in seasons:
            other = [s for s in seasons if s != test_season]
            for lead in leads:
                train_rows = usable_rows(table, lead, season_days(table.index, other))
                test_rows = usable_rows(table, lead, season_days(table.index, [test_season]))
                if len(train_rows) < 60 or len(test_rows) < 10:
                    continue
                parameter = choose_parameter(spec, table, lead, other)
                model = spec.make(parameter).fit(train_rows, lead)
                parts.append(pd.DataFrame({
                    "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                    "fold_year": test_season, "model": spec.name, "parameter": str(parameter),
                    "obs": test_rows[f"obs_h{lead}_cfs"].to_numpy(), "pred": model.predict_cfs(test_rows, lead),
                    "base": test_rows["base_cfs"].to_numpy(),
                }))
        print(f"  {spec.name} {series}: done", flush=True)
    return pd.concat(parts, ignore_index=True)
