"""Sentinel-1 water extent per river reach: data checks, flood comparison and flow -> flood-area models (EO-1).

Everything here works on pandas tables read from the frozen dataset, never on the database.
One row of a "pass table" is one reach on one UTC day: the pass that saw most of the strip
(`flood_area_km2`, `water_area_km2`, `covered_fraction` and the two quality flags).

Sentinel-1 values are known only `minimum_lag_days` after the pass (72 h from 00:00 UTC, so 3 days).
The "last pass held constant" baseline respects this: it only uses a pass at least that many days old.
"""

import numpy as np
import pandas as pd
from scipy.optimize import isotonic_regression
from scipy.stats import spearmanr

SENTINEL1_SOURCE = "sentinel1_edge_otsu_v1"
CFS_PER_M3S = 35.3147  # cubic feet per cubic metre (a flow of 1 m3/s is 35.3147 ft3/s)


# --- reading the pass table ------------------------------------------------------------------

def read_reach_passes(long: pd.DataFrame) -> pd.DataFrame:
    """One row per reach and day, with the three Sentinel-1 values and the two quality flags."""
    rows = long[(long["source"] == SENTINEL1_SOURCE) & (long["quality_flag"] == "ok")]
    values = rows.pivot(index=["node_id", "date"], columns="variable", values="value")
    flags = rows[rows["variable"] == "flood_area_km2"].set_index(["node_id", "date"])["flags"]
    passes = values.join(flags).reset_index().rename(columns={"node_id": "reach_id"})
    flag_text = passes.pop("flags").fillna("")
    passes["partial_coverage"] = flag_text.str.contains("partial_coverage")
    passes["threshold_fallback"] = flag_text.str.contains("threshold_fallback")
    passes["permanent_water_km2"] = passes["water_area_km2"] - passes["flood_area_km2"]
    passes["year"] = passes["date"].dt.year
    passes["month"] = passes["date"].dt.month
    return passes.sort_values(["reach_id", "date"]).reset_index(drop=True)


def full_coverage_passes(passes: pd.DataFrame, min_covered_fraction: float) -> pd.DataFrame:
    """Passes that saw at least `min_covered_fraction` of the strip."""
    return passes[passes["covered_fraction"] >= min_covered_fraction]


# --- data audit ------------------------------------------------------------------------------

def passes_per_reach_year(passes: pd.DataFrame) -> pd.DataFrame:
    return passes.pivot_table(index="reach_id", columns="year", values="date", aggfunc="count", fill_value=0)


def passes_per_reach_month(passes: pd.DataFrame) -> pd.DataFrame:
    return passes.pivot_table(index="reach_id", columns="month", values="date", aggfunc="count", fill_value=0)


def revisit_gaps_days(passes: pd.DataFrame) -> pd.DataFrame:
    """Days between consecutive passes of the same reach inside one year (the winter break is not a gap)."""
    ordered = passes.sort_values(["reach_id", "year", "date"])
    gap_days = ordered.groupby(["reach_id", "year"])["date"].diff().dt.days
    return ordered.assign(gap_days=gap_days).dropna(subset=["gap_days"])[["reach_id", "year", "date", "gap_days"]]


def summarise_revisit_gaps(gaps: pd.DataFrame, group_columns: list[str]) -> pd.DataFrame:
    grouped = gaps.groupby(group_columns)["gap_days"]
    return pd.DataFrame({
        "gaps": grouped.size(),
        "median_gap_days": grouped.median(),
        "p90_gap_days": grouped.quantile(0.9),
        "max_gap_days": grouped.max(),
        "share_gap_over_12_days": grouped.apply(lambda days: (days > 12).mean()),
    }).reset_index()


def quality_by_reach(passes: pd.DataFrame, min_covered_fraction: float) -> pd.DataFrame:
    """Passes, coverage and flag shares per reach."""
    grouped = passes.assign(full_coverage=passes["covered_fraction"] >= min_covered_fraction).groupby("reach_id")
    return pd.DataFrame({
        "passes": grouped.size(),
        "covered_fraction_median": grouped["covered_fraction"].median(),
        "covered_fraction_p10": grouped["covered_fraction"].quantile(0.1),
        "share_full_coverage": grouped["full_coverage"].mean(),
        "share_partial_coverage_flag": grouped["partial_coverage"].mean(),
        "share_threshold_fallback": grouped["threshold_fallback"].mean(),
    }).reset_index()


def permanent_water_stability(full_passes: pd.DataFrame) -> pd.DataFrame:
    """Normal-river water area of full-coverage passes: median per year and the spread over all passes."""
    by_year = full_passes.pivot_table(index="reach_id", columns="year", values="permanent_water_km2", aggfunc="median")
    by_year.columns = [f"permanent_water_km2_median_{year}" for year in by_year.columns]
    grouped = full_passes.groupby("reach_id")["permanent_water_km2"]
    summary = pd.DataFrame({
        "permanent_water_km2_median": grouped.median(),
        "permanent_water_km2_cv": grouped.std() / grouped.mean(),
        "permanent_water_km2_p5": grouped.quantile(0.05),
        "permanent_water_km2_p95": grouped.quantile(0.95),
    })
    return summary.join(by_year).reset_index()


def flood_area_by_month(full_passes: pd.DataFrame) -> pd.DataFrame:
    """Median flood area (km2) of full-coverage passes per reach and month."""
    return full_passes.pivot_table(index="reach_id", columns="month", values="flood_area_km2", aggfunc="median")


def find_implausible_passes(passes: pd.DataFrame, min_covered_fraction: float,
                            spike_ratio: float = 3.0, min_spike_km2: float = 50.0) -> pd.DataFrame:
    """Passes with impossible values or a lone spike.

    Impossible: flood area above water area, a negative area, or a covered fraction outside 0..1.
    Spike: a full-coverage pass above `spike_ratio` times both neighbouring full-coverage passes
    (same reach and year) and above `min_spike_km2`.
    """
    problems = []
    impossible = (passes["flood_area_km2"] > passes["water_area_km2"] + 1e-6) | (passes["flood_area_km2"] < 0) \
        | (passes["covered_fraction"] < 0) | (passes["covered_fraction"] > 1)
    problems.append(passes[impossible].assign(problem="impossible_value"))

    full = full_coverage_passes(passes, min_covered_fraction).sort_values(["reach_id", "year", "date"])
    by_season = full.groupby(["reach_id", "year"])["flood_area_km2"]
    previous_km2, next_km2 = by_season.shift(1), by_season.shift(-1)
    is_spike = ((full["flood_area_km2"] > spike_ratio * previous_km2) & (full["flood_area_km2"] > spike_ratio * next_km2)
                & (full["flood_area_km2"] > min_spike_km2))
    problems.append(full[is_spike].assign(problem="lone_spike"))
    return pd.concat(problems)[["reach_id", "date", "flood_area_km2", "water_area_km2", "covered_fraction", "problem"]]


# --- flood seasons compared ------------------------------------------------------------------

def peak_flood_by_reach_year(full_passes: pd.DataFrame) -> pd.DataFrame:
    """Largest flood area (km2) per reach and year, the day it was seen and how many passes went into it."""
    peak_rows = full_passes.loc[full_passes.groupby(["reach_id", "year"])["flood_area_km2"].idxmax()]
    counts = full_passes.groupby(["reach_id", "year"]).size().rename("full_coverage_passes")
    peaks = peak_rows[["reach_id", "year", "date", "flood_area_km2"]].rename(
        columns={"date": "peak_date", "flood_area_km2": "peak_flood_area_km2"})
    return peaks.merge(counts.reset_index(), on=["reach_id", "year"])


def peak_ratio_to_other_years(peaks: pd.DataFrame, year: int) -> pd.DataFrame:
    """Peak of `year` divided by the median peak of all the other years, per reach."""
    table = peaks.pivot(index="reach_id", columns="year", values="peak_flood_area_km2")
    other_median_km2 = table.drop(columns=year).median(axis=1)
    return pd.DataFrame({
        "peak_flood_area_km2": table[year],
        "other_years_median_peak_km2": other_median_km2,
        "ratio_to_other_years": table[year] / other_median_km2,
    }).reset_index()


def revisit_around_window(passes: pd.DataFrame, min_covered_fraction: float, first_month_day: tuple[int, int],
                          last_month_day: tuple[int, int]) -> pd.DataFrame:
    """Per reach and year, how many passes fall in the window and the longest time without a full-coverage pass."""
    rows = []
    for (reach_id, year), reach_year in passes.groupby(["reach_id", "year"]):
        start = pd.Timestamp(year=year, month=first_month_day[0], day=first_month_day[1])
        end = pd.Timestamp(year=year, month=last_month_day[0], day=last_month_day[1])
        in_window = reach_year[(reach_year["date"] >= start) & (reach_year["date"] <= end)]
        full_dates = in_window[in_window["covered_fraction"] >= min_covered_fraction]["date"]
        edges = pd.concat([pd.Series([start]), full_dates, pd.Series([end])]).sort_values()
        rows.append({"reach_id": reach_id, "year": year, "window_passes": len(in_window),
                     "window_full_coverage_passes": len(full_dates),
                     "longest_wait_for_full_pass_days": int(edges.diff().dt.days.max())})
    return pd.DataFrame(rows)


# --- flow and flood area ---------------------------------------------------------------------

def glofas_m3s_to_cfs(discharge_m3s: pd.DataFrame) -> pd.DataFrame:
    return discharge_m3s * CFS_PER_M3S


def pair_flow_with_passes(full_passes: pd.DataFrame, flow_cfs: pd.DataFrame, flow_node_by_reach: dict[str, str]) -> pd.DataFrame:
    """Flood area of each pass with the flow (cfs) at its driver node on the pass day. Passes without flow are dropped."""
    pieces = []
    for reach_id, flow_node in flow_node_by_reach.items():
        if flow_node not in flow_cfs.columns:
            continue
        reach_passes = full_passes[full_passes["reach_id"] == reach_id][["reach_id", "date", "year", "flood_area_km2"]]
        flow = flow_cfs[flow_node].rename("flow_cfs")
        pieces.append(reach_passes.merge(flow, left_on="date", right_index=True))
    paired = pd.concat(pieces).dropna(subset=["flow_cfs", "flood_area_km2"])
    return paired[paired["flow_cfs"] > 0].reset_index(drop=True)


def fit_loglog_line(flow_cfs: np.ndarray, flood_area_km2: np.ndarray) -> tuple[float, float]:
    """Straight line of log(1 + area) against log(flow). Returns (slope, intercept)."""
    slope, intercept = np.polyfit(np.log(flow_cfs), np.log1p(flood_area_km2), deg=1)
    return slope, intercept


def predict_loglog_line(line: tuple[float, float], flow_cfs: np.ndarray) -> np.ndarray:
    slope, intercept = line
    return np.expm1(slope * np.log(flow_cfs) + intercept)


def fit_isotonic_curve(flow_cfs: np.ndarray, flood_area_km2: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Non-decreasing curve of area against flow (pool-adjacent-violators). Returns (sorted flows, fitted areas)."""
    order = np.argsort(flow_cfs)
    fitted_km2 = isotonic_regression(flood_area_km2[order], increasing=True).x
    return flow_cfs[order], fitted_km2


def predict_isotonic_curve(curve: tuple[np.ndarray, np.ndarray], flow_cfs: np.ndarray) -> np.ndarray:
    """Straight lines between the fitted points; flat outside the training range."""
    return np.interp(flow_cfs, curve[0], curve[1])


def climatology_for_days(train: pd.DataFrame, target_dates: pd.Series, half_window_days: int) -> np.ndarray:
    """Mean flood area of training passes within +/- half_window_days of each target's day of year."""
    train_day = train["date"].dt.dayofyear.to_numpy()
    train_km2 = train["flood_area_km2"].to_numpy()
    means = []
    for day in target_dates.dt.dayofyear:
        near = np.abs(train_day - day) <= half_window_days
        means.append(train_km2[near].mean() if near.any() else np.nan)
    return np.array(means)


def last_pass_held_constant(target: pd.DataFrame, full_passes: pd.DataFrame, minimum_lag_days: int) -> np.ndarray:
    """Flood area of the newest pass of the same reach and year that was already known `minimum_lag_days` earlier."""
    wanted = target[["reach_id", "date", "year"]].copy()
    wanted["cutoff_date"] = wanted["date"] - pd.Timedelta(days=minimum_lag_days)
    known = full_passes[["reach_id", "date", "year", "flood_area_km2"]].rename(
        columns={"date": "known_pass_date", "flood_area_km2": "last_pass_km2", "year": "known_year"})
    merged = pd.merge_asof(wanted.sort_values("cutoff_date"), known.sort_values("known_pass_date"),
                           left_on="cutoff_date", right_on="known_pass_date", by="reach_id", direction="backward")
    merged["last_pass_km2"] = merged["last_pass_km2"].where(merged["known_year"] == merged["year"])
    return merged.set_index(wanted.sort_values("cutoff_date").index)["last_pass_km2"].reindex(target.index).to_numpy()


def leave_one_year_out_predictions(paired: pd.DataFrame, full_passes: pd.DataFrame, minimum_lag_days: int,
                                   climatology_half_window_days: int) -> pd.DataFrame:
    """For one reach: predict each year from a fit on the other years, with the two baselines beside it."""
    pieces = []
    for held_out_year in sorted(paired["year"].unique()):
        train = paired[paired["year"] != held_out_year]
        test = paired[paired["year"] == held_out_year].copy()
        if len(train) < 10 or train["flow_cfs"].nunique() < 3:
            continue
        flow, area = train["flow_cfs"].to_numpy(), train["flood_area_km2"].to_numpy()
        test["loglog_km2"] = predict_loglog_line(fit_loglog_line(flow, area), test["flow_cfs"].to_numpy())
        test["isotonic_km2"] = predict_isotonic_curve(fit_isotonic_curve(flow, area), test["flow_cfs"].to_numpy())
        # The climatology uses all full-coverage passes of the other years, not only those with a flow value
        other_years = full_passes[(full_passes["reach_id"] == test["reach_id"].iloc[0]) & (full_passes["year"] != held_out_year)]
        test["climatology_km2"] = climatology_for_days(other_years, test["date"], climatology_half_window_days)
        test["last_pass_km2"] = last_pass_held_constant(test, full_passes, minimum_lag_days)
        pieces.append(test)
    return pd.concat(pieces) if pieces else pd.DataFrame()


def score_prediction(observed_km2: np.ndarray, predicted_km2: np.ndarray) -> dict[str, float]:
    error = predicted_km2 - observed_km2
    total_variation = ((observed_km2 - observed_km2.mean()) ** 2).sum()
    return {
        "rmse_km2": float(np.sqrt((error ** 2).mean())),
        "mae_km2": float(np.abs(error).mean()),
        "r2": float(1 - (error ** 2).sum() / total_variation) if total_variation > 0 else np.nan,
    }


def score_models_for_reach(predictions: pd.DataFrame, model_columns: list[str]) -> pd.DataFrame:
    """Score every model on the same rows (rows where all models have a prediction)."""
    complete = predictions.dropna(subset=model_columns + ["flood_area_km2"])
    rows = []
    for column in model_columns:
        scores = score_prediction(complete["flood_area_km2"].to_numpy(), complete[column].to_numpy())
        rows.append({"model": column.removesuffix("_km2"), "n_passes": len(complete), **scores})
    return pd.DataFrame(rows)


def flow_flood_rank_correlation(paired: pd.DataFrame) -> float:
    if len(paired) < 5:
        return np.nan
    return float(spearmanr(paired["flow_cfs"], paired["flood_area_km2"]).statistic)
