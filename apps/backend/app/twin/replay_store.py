"""Everything the dashboard can show for the replay window, read from the database once at API startup (ADR-054).

The replay is historical, so none of it changes while the API runs. Reading it once makes every request fast and
keeps the dashboard working if the database connection drops later. Restart the API after a data load or a
forecast build to pick up the change.
"""

import datetime as dt
from dataclasses import dataclass
from functools import cached_property

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.forecast.forecast_reader import read_forecasts, read_skill
from app.models import ImergRainfall, Sentinel1ReachWater
from app.twin.copied_row import without_copied_readings, without_forecasts_from_copied_readings
from app.twin.node_readings import ReadingLookup, read_daily_readings, readings_by_node_and_day
from app.twin.river_network import read_network
from app.twin.replay_clock import issue_day

DAYS_BEFORE_WINDOW = 16  # two weeks of history plus 3 days for the change reason, at the window's first day
DAYS_AFTER_WINDOW = 3  # what happened on the forecast days, at the window's last day
WATER_SEASON_START = (6, 1)  # satellite passes are shown from 1 June of the window's first year


@dataclass
class ReplayStore:
    first_day: dt.date
    last_day: dt.date
    network: dict
    readings: pd.DataFrame  # node_id, observed_on, inflow_cfs, outflow_cfs, level_ft, source
    measured: pd.DataFrame  # the same, and always the real gauge readings, also in a gauge-off simulation (ADR-056)
    forecasts: pd.DataFrame  # node_id, issued_on, lead_days, target_on, model, flow_cfs, low_cfs, high_cfs
    skill: pd.DataFrame  # node_id, lead_days, served_pnse, seasons, days, range_coverage, flood_range_coverage
    rain: pd.DataFrame  # node_id, observed_on, rainfall_mm
    passes: pd.DataFrame  # reach_id, acquired_at, flood_area_km2, normal_water_km2, covered_fraction

    @cached_property
    def reading_lookup(self) -> ReadingLookup:
        return readings_by_node_and_day(self.readings)

    @cached_property
    def measured_lookup(self) -> ReadingLookup:
        return readings_by_node_and_day(self.measured)


async def read_local_rain(session: AsyncSession, first: dt.date, last: dt.date) -> pd.DataFrame:
    """IMERG Late rain over each node's local catchment (the land between it and the next nodes upstream)."""
    result = await session.execute(
        select(ImergRainfall.node_id, ImergRainfall.observed_on, ImergRainfall.local_rainfall_mm)
        .where(ImergRainfall.run == "late", ImergRainfall.observed_on.between(first, last),
               ImergRainfall.local_rainfall_mm.is_not(None))
        .order_by(ImergRainfall.node_id, ImergRainfall.observed_on))
    return pd.DataFrame(result.all(), columns=["node_id", "observed_on", "rainfall_mm"])


async def read_passes(session: AsyncSession, first: dt.datetime, last: dt.datetime) -> pd.DataFrame:
    """Sentinel-1 water per reach and pass, oldest first. Normal water is the JRC permanent water (ADR-027)."""
    result = await session.execute(
        select(Sentinel1ReachWater.reach_id, Sentinel1ReachWater.acquired_at, Sentinel1ReachWater.flood_area_km2,
               Sentinel1ReachWater.permanent_water_km2, Sentinel1ReachWater.covered_fraction)
        .where(Sentinel1ReachWater.acquired_at.between(first, last))
        .order_by(Sentinel1ReachWater.acquired_at))
    passes = pd.DataFrame(result.all(), columns=["reach_id", "acquired_at", "flood_area_km2", "normal_water_km2",
                                                 "covered_fraction"])
    return passes.dropna()  # a pass with no valid pixels has no areas


async def load_replay_store(session: AsyncSession, first_day: dt.date, last_day: dt.date) -> ReplayStore:
    water_start = dt.datetime(first_day.year, *WATER_SEASON_START, tzinfo=dt.UTC)
    water_end = dt.datetime.combine(last_day + dt.timedelta(days=1), dt.time(23, 59), tzinfo=dt.UTC)
    readings = await read_daily_readings(session, first_day - dt.timedelta(days=DAYS_BEFORE_WINDOW),
                                         last_day + dt.timedelta(days=DAYS_AFTER_WINDOW))
    readings = without_copied_readings(readings)
    forecasts = await read_forecasts(session, issue_day(first_day), issue_day(last_day))
    return ReplayStore(
        first_day=first_day,
        last_day=last_day,
        network=await read_network(session),
        readings=readings,
        measured=readings,
        forecasts=without_forecasts_from_copied_readings(forecasts),
        skill=await read_skill(session),
        rain=await read_local_rain(session, first_day - dt.timedelta(days=DAYS_BEFORE_WINDOW), last_day),
        passes=await read_passes(session, water_start, water_end),
    )
