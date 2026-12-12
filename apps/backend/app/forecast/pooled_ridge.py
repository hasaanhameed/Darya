"""R4: transfer across series (docs/PLAN_ROUND6.md).

Every series gets the same scale-free inputs, so one ridge can learn from all of them: lags and upstream flows are
taken relative to the last known log flow, dam levels as a z-score per series. Pooling multiplies the training rows
by about 7. `partial_pooling` fits each series on its own rows, pulled toward the pooled weights.
"""

import numpy as np
import pandas as pd

from app.forecast import folds
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, usable_rows
from app.forecast.forward_evaluation import DEFAULT_PARAMETER, earlier_dates, forward_choose_parameter
from app.forecast.glofas_prior import PriorRidge, ridge_weights_raw_units

LEVEL_REFERENCE_BEFORE = "2025-01-01"          # level z-scores use rows before the first test year


def shared_table(table: pd.DataFrame) -> pd.DataFrame:
    """The scale-free inputs of one series' default table, plus its base and target columns."""
    own = table["own_lag1"]
    shared = pd.DataFrame(index=table.index)
    shared["own_change2"] = table["own_lag2"] - own
    shared["own_change3"] = table["own_lag3"] - own
    companion = [c for c in table.columns if c.startswith(("inflow_cfs_lag", "outflow_cfs_lag"))]
    for k, column in enumerate(sorted(companion), start=1):
        shared[f"companion{k}"] = table[column] - own
    upstream = [c for c in table.columns if c.endswith(tuple(f"_outflow_lag{k}" for k in (1, 2, 3)))]
    for k in (1, 2, 3):
        columns = [c for c in upstream if c.endswith(f"_lag{k}")]
        total = np.expm1(table[columns]).sum(axis=1, min_count=1) if columns else pd.Series(np.nan, index=table.index)
        shared[f"upstream{k}"] = (np.log1p(total) - own).fillna(0.0) if columns else 0.0
    shared["has_upstream"] = float(bool(upstream))
    reference = table.loc[table.index < LEVEL_REFERENCE_BEFORE, "level_ft_lag1"]
    for k in (1, 2):
        shared[f"level_z{k}"] = (table[f"level_ft_lag{k}"] - reference.mean()) / (reference.std() or 1.0)
    shared[["doy_sin", "doy_cos"]] = table[["doy_sin", "doy_cos"]]
    targets = [c for c in table.columns if c.endswith("_cfs") and not c.startswith(("inflow", "outflow"))]
    return pd.concat([shared, table[targets]], axis=1)


def stacked_rows(tables: dict[str, pd.DataFrame], lead: int, dates_of) -> pd.DataFrame:
    """All series' usable rows for `lead` on the dates `dates_of(table)` gives, with one 0/1 column per series."""
    parts = []
    for series, table in tables.items():
        rows = usable_rows(table, lead, dates_of(table)).copy()
        for other in tables:
            rows[f"series_{other}"] = float(other == series)
        parts.append(rows)
    return pd.concat(parts)


def pooled_alpha(tables: dict[str, pd.DataFrame], lead: int, test_year: int, grid: list[float]) -> float:
    """Penalty with the lowest mean SSE ratio against persistence on earlier supplementary years, pooled over series."""
    losses = {alpha: [] for alpha in grid}
    for year in [y for y in folds.SUPPLEMENTARY_YEARS if y < test_year]:
        fit = stacked_rows(tables, lead, lambda t: earlier_dates(t.index, year))
        check = stacked_rows(tables, lead, lambda t: t.index[t.index.year == year])
        if len(fit) < 60 or len(check) < 10:
            continue
        for alpha in grid:
            observed = check[f"obs_h{lead}_cfs"].to_numpy()
            predicted = Ridge(alpha).fit(fit, lead).predict_cfs(check, lead)
            losses[alpha].append(np.sum((observed - predicted) ** 2) / np.sum((observed - check["base_cfs"].to_numpy()) ** 2))
    scored = {alpha: np.mean(v) for alpha, v in losses.items() if v}
    return min(scored, key=scored.get) if scored else DEFAULT_PARAMETER


def pooled_frame(tables: dict[str, pd.DataFrame], test_years: list[int], leads: tuple[int, ...], grid: list[float],
                 partial: bool = False) -> pd.DataFrame:
    """Forward forecasts of the pooled ridge (or of per-series ridges pulled toward it)."""
    parts = []
    for year in test_years:
        for lead in leads:
            alpha = pooled_alpha(tables, lead, year, grid)
            train = stacked_rows(tables, lead, lambda t: earlier_dates(t.index, year))
            pooled = Ridge(alpha).fit(train, lead)
            prior = ridge_weights_raw_units(train, lead, alpha).filter(regex="^(?!series_)") if partial else None
            for series, table in tables.items():
                test = stacked_rows({series: table}, lead, lambda t: t.index[t.index.year == year])
                if len(test) < 10:
                    continue
                if partial:
                    test = test.drop(columns=[c for c in test.columns if c.startswith("series_")])
                    spec = ModelSpec("partial", lambda a: PriorRidge(a, prior), grid)
                    own_alpha = forward_choose_parameter(spec, table, lead, year)
                    model = PriorRidge(own_alpha, prior).fit(usable_rows(table, lead, earlier_dates(table.index, year)), lead)
                else:
                    for other in tables:
                        test[f"series_{other}"] = float(other == series)
                    model = pooled
                parts.append(pd.DataFrame({
                    "date": test.index + pd.Timedelta(days=lead - 1), "series": series, "lead": lead, "fold_year": year,
                    "obs": test[f"obs_h{lead}_cfs"].to_numpy(), "pred": model.predict_cfs(test, lead),
                    "base": test["base_cfs"].to_numpy()}))
    return pd.concat(parts, ignore_index=True)
