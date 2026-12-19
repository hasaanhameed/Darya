"""Checks behind the E0 data card. Every function reads the frozen long table and returns a DataFrame."""

import pandas as pd

from app.forecast.long_table import GLOFAS_SOURCE, WAPDA_SOURCE

CFS_PER_M3S = 35.3147  # display and comparison only; stored values keep their native units


def usable(long: pd.DataFrame, source: str, variable: str) -> pd.DataFrame:
    return long[(long["source"] == source) & (long["variable"] == variable) & (long["quality_flag"] == "ok")]


def daily_series(long: pd.DataFrame, source: str, node_id: str, variable: str) -> pd.Series:
    """One node's usable values as a daily series; missing days are empty."""
    rows = usable(long, source, variable)
    series = rows[rows["node_id"] == node_id].set_index("date")["value"]
    return series.asfreq("D") if len(series) else series


def measured_days_by_year(long: pd.DataFrame, node_ids: list[str], years: list[int]) -> pd.DataFrame:
    """Days with a usable measured outflow, per node and year (the gap heatmap)."""
    rows = usable(long, WAPDA_SOURCE, "outflow_cfs")
    counts = rows.groupby(["node_id", rows["date"].dt.year]).size().unstack(fill_value=0)
    return counts.reindex(index=node_ids, columns=years, fill_value=0)


def yearly_peaks(long: pd.DataFrame, source: str, variable: str) -> pd.DataFrame:
    """The largest usable value per node and year, with its date."""
    rows = usable(long, source, variable)
    peaks = rows.loc[rows.groupby(["node_id", rows["date"].dt.year])["value"].idxmax()]
    return peaks.assign(year=peaks["date"].dt.year)[["node_id", "year", "date", "value"]]


def capacity_exceedances(long: pd.DataFrame, thresholds: pd.DataFrame) -> pd.DataFrame:
    """Days where measured inflow or outflow, or GloFAS flow, is above the site's design capacity."""
    measured = long[(long["source"] == WAPDA_SOURCE) & long["variable"].isin(["inflow_cfs", "outflow_cfs"])]
    modelled = usable(long, GLOFAS_SOURCE, "discharge_m3s")
    flows = pd.concat([
        measured.assign(flow_cfs=measured["value"]),
        modelled.assign(flow_cfs=modelled["value"] * CFS_PER_M3S),
    ])
    flows = flows.merge(thresholds[["node_id", "design_capacity_cfs"]], on="node_id")
    above = flows[flows["flow_cfs"] > flows["design_capacity_cfs"]]
    return above[["node_id", "source", "variable", "date", "flow_cfs", "design_capacity_cfs", "quality_flag"]]


def withdrawal_by_month(long: pd.DataFrame) -> pd.DataFrame:
    """Measured inflow minus outflow on the same day, averaged by node and calendar month.

    At barrages this is mostly canal withdrawal; at dams it also includes filling or emptying the reservoir.
    """
    rows = long[(long["source"] == WAPDA_SOURCE) & (long["quality_flag"] == "ok")
                & long["variable"].isin(["inflow_cfs", "outflow_cfs"])]
    wide = rows.pivot_table(index=["node_id", "date"], columns="variable", values="value").dropna()
    difference = (wide["inflow_cfs"] - wide["outflow_cfs"]).rename("withdrawal_cfs").reset_index()
    return (difference.groupby(["node_id", difference["date"].dt.month.rename("month")])["withdrawal_cfs"]
            .agg(["mean", "median", "count"]).reset_index())


def lagged_correlations(upstream: pd.Series, downstream: pd.Series, max_lag_days: int,
                        months: list[int]) -> pd.Series:
    """Correlation of day-to-day changes downstream with upstream changes `lag` days earlier, for each lag.

    Day-to-day changes are used because the raw flows share one seasonal cycle, which would make every
    lag look alike. Only days in `months` are scored.
    """
    up_change, down_change = upstream.diff(), downstream.diff()
    in_months = down_change.index.month.isin(months)
    return pd.Series({
        lag: down_change[in_months].corr(up_change.shift(lag, freq="D").reindex(down_change.index)[in_months])
        for lag in range(max_lag_days + 1)
    }, name="correlation")


def monthly_volume_ratio(downstream: pd.Series, upstream: list[pd.Series]) -> pd.Series:
    """Monthly total downstream flow divided by the monthly total of the upstream flows.

    Only days where every series has a value count. Monthly totals smooth over travel times of a few days.
    """
    frame = pd.concat([downstream.rename("down")] + [s.rename(f"up{i}") for i, s in enumerate(upstream)], axis=1)
    frame = frame.dropna()
    monthly = frame.resample("MS").sum()
    days = frame["down"].resample("MS").count()
    ratio = monthly["down"] / monthly.drop(columns="down").sum(axis=1)
    return ratio[days >= 20]


def measured_to_glofas_ratio_by_year(long: pd.DataFrame, node_ids: list[str]) -> pd.DataFrame:
    """Yearly total of measured inflow divided by GloFAS flow on the same days, per node.

    A ratio that jumps between years points to a rating or unit change in the measured series.
    """
    measured = usable(long, WAPDA_SOURCE, "inflow_cfs")[["node_id", "date", "value"]]
    modelled = usable(long, GLOFAS_SOURCE, "discharge_m3s")[["node_id", "date", "value"]]
    both = measured.merge(modelled, on=["node_id", "date"], suffixes=("_measured", "_glofas"))
    both = both[both["node_id"].isin(node_ids)]
    totals = both.groupby(["node_id", both["date"].dt.year.rename("year")])[["value_measured", "value_glofas"]].sum()
    return (totals["value_measured"] / (totals["value_glofas"] * CFS_PER_M3S)).unstack("year")


def reporting_patterns(long: pd.DataFrame) -> pd.DataFrame:
    """Per node: how often measured inflow equals outflow, and how often flows are round thousands.

    Inflow always equal to outflow means the site reports pass-through, so withdrawal can't be measured.
    Mostly round numbers suggest set or estimated values rather than gauge readings.
    """
    rows = long[(long["source"] == WAPDA_SOURCE) & (long["quality_flag"] == "ok")
                & long["variable"].isin(["inflow_cfs", "outflow_cfs"])]
    wide = rows.pivot_table(index=["node_id", "date"], columns="variable", values="value").dropna()
    equal = (wide["inflow_cfs"] == wide["outflow_cfs"]).groupby("node_id").mean()
    round_inflow = (wide["inflow_cfs"] % 1000 == 0).groupby("node_id").mean()
    round_outflow = (wide["outflow_cfs"] % 1000 == 0).groupby("node_id").mean()
    return pd.DataFrame({"share_inflow_equals_outflow": equal, "share_inflow_round_1000": round_inflow,
                         "share_outflow_round_1000": round_outflow}).round(2)


CATEGORY_COLUMNS = ["low_cfs", "medium_cfs", "high_cfs", "very_high_cfs", "exceptional_cfs"]


def category_days_by_year(long: pd.DataFrame, thresholds: pd.DataFrame) -> pd.DataFrame:
    """Days of measured outflow at or above each FFC category, per node and year."""
    rows = usable(long, WAPDA_SOURCE, "outflow_cfs").merge(thresholds[["node_id"] + CATEGORY_COLUMNS], on="node_id")
    at_or_above = pd.DataFrame({column.removesuffix("_cfs"): rows["value"] >= rows[column]
                                for column in CATEGORY_COLUMNS})
    at_or_above[["node_id", "year"]] = rows[["node_id"]].assign(year=rows["date"].dt.year)
    return at_or_above.groupby(["node_id", "year"]).sum()


def flag_counts(long: pd.DataFrame) -> pd.DataFrame:
    """How often each flag appears, per source and variable, and whether it excludes the value."""
    rows = long[long["flags"].fillna("") != ""]
    exploded = rows.assign(flag=rows["flags"].str.split(";")).explode("flag")
    return (exploded.groupby(["source", "variable", "flag", "quality_flag"]).size()
            .rename("values").reset_index())
