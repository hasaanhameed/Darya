"""E10 learning curve: the E1 ridge trained on only the nearest k other years (plan E10, route d).

For a held-out test year, the other measured years are ordered by distance to it (ties: the earlier year
first), so the choice is fixed and does not depend on any score. k = 1 uses the nearest year, and so on.
The 30-day purge of folds.train_dates still applies. The ridge penalty is chosen as in E1
(evaluation.choose_parameter, on the supplementary years), but only from the same k years plus the
validation year being scored, so the choice never sees more data than the model will.
"""

import pandas as pd

from app.forecast import folds
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, choose_parameter, usable_rows
from app.forecast.tabular import LEADS

MIN_TRAIN_ROWS = 60
MIN_TEST_ROWS = 10


def nearest_years(test_year: int, available_years: list[int], k: int) -> list[int]:
    """The k years other than `test_year`, nearest first (earlier year first on a tie)."""
    others = sorted((year for year in available_years if year != test_year), key=lambda y: (abs(y - test_year), y))
    return others[:k]


def learning_curve_frame(tables: dict[str, pd.DataFrame], test_years: list[int], year_counts: list[int],
                         alpha_grid: list[float], leads=LEADS) -> pd.DataFrame:
    """Forecast frame like evaluation.forecast_frame. Model name is `ridge_last<k>`; `parameter` is the chosen alpha.

    A `year_counts` entry larger than the years available means "all other years". Columns also include
    `train_years` (the years used) and `train_rows`.
    """
    spec = ModelSpec("ridge", lambda alpha: Ridge(alpha), alpha_grid)
    parts = []
    for series, table in tables.items():
        available_years = sorted(table.index.year.unique())
        for test_year in test_years:
            test_days = table.index[table.index.year == test_year]
            for k in year_counts:
                chosen = nearest_years(test_year, available_years, k)
                validation_years = [y for y in folds.inner_validation_years(test_year) if y in available_years]
                kept_years = set(chosen) | set(validation_years)
                restricted = table[table.index.year.isin(kept_years)]
                train_days = folds.train_dates(restricted.index, [test_year])
                train_days = train_days[train_days.year.isin(chosen)]
                for lead in leads:
                    train_rows = usable_rows(table, lead, train_days)
                    test_rows = usable_rows(table, lead, test_days)
                    if len(train_rows) < MIN_TRAIN_ROWS or len(test_rows) < MIN_TEST_ROWS:
                        continue
                    alpha = choose_parameter(spec, restricted, lead, test_year)
                    model = Ridge(alpha).fit(train_rows, lead)
                    parts.append(pd.DataFrame({
                        "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead,
                        "fold_year": test_year, "model": f"ridge_last{k}", "parameter": str(alpha),
                        "obs": test_rows[f"obs_h{lead}_cfs"].to_numpy(), "pred": model.predict_cfs(test_rows, lead),
                        "base": test_rows["base_cfs"].to_numpy(), "train_years": ",".join(map(str, sorted(chosen))),
                        "train_rows": len(train_rows)}))
    return pd.concat(parts, ignore_index=True)
