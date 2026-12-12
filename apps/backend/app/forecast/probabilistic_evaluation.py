"""Score probabilistic forecasts for E6: CRPS, PIT, interval coverage and width, and flood-category probabilities.

`row_scores` gives one line per forecast; `score_forecast` sums those lines into small tables keyed by
series, lead, fold year and period (all days, or the monsoon), so tables from different models can be
pooled later by adding counts. The reference forecast (persistence plus climatological spread) is
scored the same way and merged in for the skill scores.
"""

import numpy as np
import pandas as pd

from app.forecast import folds
from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.probabilistic_forecast import NOMINAL_LEVELS, ProbForecast
from app.forecast.probabilistic_scores import (category_cdf_terms, crps_from_quantiles, pit_values,
                                               ranked_probability_score)
from app.forecast.reference_tables import read_ffc_thresholds
from app.forecast.targets import TARGETS

CATEGORY_NAMES = ["low", "medium", "high", "very_high", "exceptional"]
PIT_BINS = 10
PROBABILITY_BINS = np.array([0, 0.01, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 1.0001])
ROW_KEYS = ["date", "series", "lead", "fold_year"]
GROUP_OF = {target.key: target.group for target in TARGETS}


def category_thresholds() -> dict[str, list[float]]:
    """The five FFC thresholds (cfs) of every outflow series; inflow series have none."""
    table = read_ffc_thresholds().set_index("node_id")
    return {target.key: [float(table.loc[target.node_id, f"{name}_cfs"]) for name in CATEGORY_NAMES]
            for target in TARGETS if target.variable == "outflow_cfs"}


def row_scores(forecast: ProbForecast) -> pd.DataFrame:
    """One line per forecast with every score; category columns are empty for series without FFC thresholds."""
    meta, quantiles = forecast.meta, forecast.quantiles
    obs = meta["obs"].to_numpy()
    rows = meta[ROW_KEYS].copy()
    rows["crps_cfs"] = crps_from_quantiles(obs, quantiles, QUANTILE_LEVELS)
    rows["pit"] = pit_values(obs, quantiles, QUANTILE_LEVELS)
    for nominal in NOMINAL_LEVELS:
        label = int(round(nominal * 100))
        low, high = forecast.intervals[nominal]
        rows[f"covered_{label}"] = ((obs >= low) & (obs <= high)).astype(float)
        rows[f"width_{label}_cfs"] = high - low
    thresholds = category_thresholds()
    p_at_least = np.full((len(rows), len(CATEGORY_NAMES)), np.nan)
    observed_at_least = np.full_like(p_at_least, np.nan)
    rps = np.full(len(rows), np.nan)
    for series, limits in thresholds.items():
        chosen = (meta["series"] == series).to_numpy()
        below = category_cdf_terms(quantiles[chosen], QUANTILE_LEVELS, limits)
        p_at_least[chosen] = 1 - below
        observed_at_least[chosen] = obs[chosen][:, None] >= np.array(limits)[None, :]
        rps[chosen] = ranked_probability_score(below, obs[chosen], limits)
        rows.loc[chosen, "low_cfs"] = limits[0]
        rows.loc[chosen, "medium_cfs"] = limits[1]
    for k, name in enumerate(CATEGORY_NAMES):
        rows[f"p_{name}"], rows[f"o_{name}"] = p_at_least[:, k], observed_at_least[:, k]
    rows["rps"] = rps
    rows["group"] = rows["series"].map(GROUP_OF)
    return rows


def with_periods(rows: pd.DataFrame) -> pd.DataFrame:
    """Each line twice: in period 'all' and, when the target day is in July-September, in period 'monsoon'."""
    monsoon = rows[rows["date"].dt.month.isin(folds.MONSOON_MONTHS)]
    return pd.concat([rows.assign(period="all"), monsoon.assign(period="monsoon")], ignore_index=True)


def score_forecast(forecast: ProbForecast, reference_rows: pd.DataFrame | None) -> dict[str, pd.DataFrame]:
    """Small score tables for one model and seed. `reference_rows` is row_scores() of the reference forecast."""
    rows = row_scores(forecast)
    if reference_rows is not None:
        rename = {c: f"{c}_ref" for c in reference_rows.columns if c not in ROW_KEYS + ["group"]}
        rows = rows.merge(reference_rows.drop(columns=["group"]).rename(columns=rename), on=ROW_KEYS, how="left")
    rows = with_periods(rows)
    keys = ["fold_year", "period", "series", "lead"]
    tables = {}

    aggregates = {"n": ("crps_cfs", "size"), "crps_cfs": ("crps_cfs", "mean")}
    if reference_rows is not None:
        aggregates["crps_ref_cfs"] = ("crps_cfs_ref", "mean")
    tables["crps"] = rows.groupby(keys).agg(**aggregates).reset_index()

    coverage = []
    for label in (80, 95):
        for subset, chosen in (("all", rows["covered_80"].notna()), ("ge_low", rows["o_low"] == 1),
                               ("ge_medium", rows["o_medium"] == 1)):
            part = rows[chosen]
            counted = part.groupby(keys).agg(n=(f"covered_{label}", "size"), covered=(f"covered_{label}", "sum"),
                                             width_sum_cfs=(f"width_{label}_cfs", "sum")).reset_index()
            coverage.append(counted.assign(nominal=label, subset=subset))
    tables["coverage"] = pd.concat(coverage, ignore_index=True)

    pit_bin = np.minimum((rows["pit"] * PIT_BINS).astype(int), PIT_BINS - 1)
    tables["pit"] = rows.assign(pit_bin=pit_bin).groupby(["fold_year", "period", "group", "pit_bin"]).size().rename("n").reset_index()

    outflow = rows[rows["rps"].notna()]
    category = []
    for name in CATEGORY_NAMES:
        part = outflow.assign(brier=(outflow[f"p_{name}"] - outflow[f"o_{name}"]) ** 2)
        specs = {"n": ("brier", "size"), "events": (f"o_{name}", "sum"), "brier_sum": ("brier", "sum")}
        if reference_rows is not None:
            part = part.assign(brier_ref=(part[f"p_{name}_ref"] - part[f"o_{name}_ref"]) ** 2)
            specs["brier_ref_sum"] = ("brier_ref", "sum")
        category.append(part.groupby(keys).agg(**specs).reset_index().assign(category=name))
    tables["category"] = pd.concat(category, ignore_index=True)
    rps_specs = {"n": ("rps", "size"), "rps_sum": ("rps", "sum")}
    if reference_rows is not None:
        rps_specs["rps_ref_sum"] = ("rps_ref", "sum")
    tables["rps"] = outflow.groupby(keys).agg(**rps_specs).reset_index()

    reliability = []
    for name in ("low", "medium"):
        binned = outflow.assign(probability_bin=np.digitize(outflow[f"p_{name}"], PROBABILITY_BINS) - 1)
        reliability.append(binned.groupby(["fold_year", "period", "probability_bin"]).agg(
            n=(f"p_{name}", "size"), probability_sum=(f"p_{name}", "sum"), events=(f"o_{name}", "sum")).reset_index().assign(category=name))
    tables["reliability"] = pd.concat(reliability, ignore_index=True)

    events = rows[(rows["o_low"] == 1)]
    tables["events"] = events[["fold_year", "period", "date", "series", "lead", "covered_80", "covered_95", "o_medium"]]
    return {name: table.assign(model=forecast.model, seed=forecast.seed) for name, table in tables.items()}
