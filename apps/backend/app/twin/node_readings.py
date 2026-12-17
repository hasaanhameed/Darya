"""Measured daily flows and levels per node: FFC annual flood reports and WAPDA hydel synopsis.

A node uses FFC when FFC reports it in the asked window, otherwise WAPDA. FFC's and WAPDA's dates differ by one day
at the WAPDA dams (ADR-052), so the two are never mixed at one node. Flagged values are emptied first.
"""

import datetime as dt

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DailyObservation, FfcDailyFlow
from app.twin.usable_values import drop_flagged_values

FFC_SOURCE = "FFC annual flood report"
WAPDA_SOURCE = "WAPDA hydel synopsis"
ESTIMATE_SOURCE = "Darya estimate from the other gauges"  # stands in for a switched-off gauge (ADR-056)
COLUMNS = ["node_id", "observed_on", "inflow_cfs", "outflow_cfs", "level_ft", "source"]
FIELDS = ["inflow_cfs", "outflow_cfs", "level_ft"]


async def read_ffc(session: AsyncSession, first: dt.date, last: dt.date) -> pd.DataFrame:
    result = await session.execute(
        select(FfcDailyFlow.node_id, FfcDailyFlow.observed_on, FfcDailyFlow.inflow_cfs, FfcDailyFlow.outflow_cfs,
               FfcDailyFlow.level_ft, FfcDailyFlow.flags)
        .where(FfcDailyFlow.observed_on.between(first, last)))
    rows = pd.DataFrame(result.all(), columns=[*COLUMNS[:5], "flags"])
    return drop_flagged_values(rows, FIELDS).drop(columns="flags").assign(source=FFC_SOURCE)


async def read_wapda(session: AsyncSession, first: dt.date, last: dt.date) -> pd.DataFrame:
    result = await session.execute(
        select(DailyObservation.node_id, DailyObservation.observed_on, DailyObservation.inflow_cfs,
               DailyObservation.outflow_total_cfs, DailyObservation.level_ft, DailyObservation.flags)
        .where(DailyObservation.observed_on.between(first, last)))
    rows = pd.DataFrame(result.all(), columns=["node_id", "observed_on", "inflow_cfs", "outflow_total_cfs",
                                               "level_ft", "flags"])
    rows = drop_flagged_values(rows, ["inflow_cfs", "outflow_total_cfs", "level_ft"]).drop(columns="flags")
    return rows.rename(columns={"outflow_total_cfs": "outflow_cfs"}).assign(source=WAPDA_SOURCE)


async def read_daily_readings(session: AsyncSession, first: dt.date, last: dt.date) -> pd.DataFrame:
    """One row per node and day in [first, last]: inflow_cfs, outflow_cfs, level_ft and their source."""
    ffc = await read_ffc(session, first, last)
    wapda = await read_wapda(session, first, last)
    wapda = wapda[~wapda["node_id"].isin(ffc["node_id"].unique())]
    readings = pd.concat([frame for frame in (ffc, wapda) if not frame.empty], ignore_index=True)
    if readings.empty:
        return pd.DataFrame(columns=COLUMNS)
    return readings[COLUMNS].sort_values(["node_id", "observed_on"], ignore_index=True)


def reading_kind(source: str) -> str:
    return "estimated" if source == ESTIMATE_SOURCE else "measured"


ReadingLookup = dict[tuple[str, dt.date], dict]


def readings_by_node_and_day(readings: pd.DataFrame) -> ReadingLookup:
    """Each reading row under its node and day. The routes look up hundreds of values per dashboard day, and
    searching the table for each one made Play slow."""
    return {(row["node_id"], row["observed_on"]): row for row in readings.to_dict("records")}


def value_on(readings: ReadingLookup, node_id: str, field: str, day: dt.date) -> float | None:
    row = readings.get((node_id, day))
    return float(row[field]) if row is not None and pd.notna(row[field]) else None


def latest_value(readings: ReadingLookup, node_id: str, field: str, day: dt.date,
                 max_age_days: int = 2) -> dict | None:
    """The newest value of `field` at a node on or before `day`, at most `max_age_days` old, as a Reading."""
    for age in range(max_age_days + 1):
        observed_on = day - dt.timedelta(days=age)
        value = value_on(readings, node_id, field, observed_on)
        if value is not None:
            source = readings[(node_id, observed_on)]["source"]
            return {"value": value, "observed_at": observed_on.isoformat(), "source": source,
                    "kind": reading_kind(source)}
    return None
