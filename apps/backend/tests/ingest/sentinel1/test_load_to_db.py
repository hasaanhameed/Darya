import datetime as dt

import pandas as pd
import pytest
from shapely.geometry import box
from sqlalchemy import select

from app.ingest.sentinel1.load_to_db import load_rows
from app.models import Sentinel1ReachWater, Sentinel1Scene

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

# Far in the future, so tests never touch loaded data.
AUG_25, AUG_26 = dt.date(2099, 8, 25), dt.date(2099, 8, 26)


def at(day: dt.date) -> pd.Timestamp:
    return pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=1)


def scenes(days=(AUG_25,)):
    return pd.DataFrame([
        {"scene_id": f"TEST_{day:%Y%m%d}", "platform": "S1A", "acquired_at": at(day), "orbit_direction": "DESCENDING",
         "relative_orbit": 5, "footprint": box(68, 26, 70, 28)}
        for day in days
    ])


def water_rows(days=(AUG_25,), water_km2=300.0):
    """Rows shaped like the output of cleaning.build_water_rows."""
    return pd.DataFrame([
        {"reach_id": "taunsa_guddu", "pass_id": f"S1A_{day:%Y%m%d}_005", "acquired_at": at(day),
         "scene_ids": [f"TEST_{day:%Y%m%d}"], "covered_fraction": 0.95, "valid_area_km2": 950.0,
         "water_area_km2": water_km2, "permanent_water_km2": 50.0, "flood_area_km2": 260.0,
         "threshold_db": float("nan"), "method_version": "edge_otsu_v1", "flags": []}
        for day in days
    ])


async def stored_water(session):
    since = dt.datetime(2099, 1, 1, tzinfo=dt.UTC)
    return (await session.scalars(
        select(Sentinel1ReachWater).where(Sentinel1ReachWater.acquired_at >= since)
        .order_by(Sentinel1ReachWater.acquired_at)
    )).all()


async def stored_scenes(session):
    return (await session.scalars(select(Sentinel1Scene).where(Sentinel1Scene.scene_id.like("TEST_%")))).all()


async def test_loads_scenes_and_water_rows(db_session):
    inserted = await load_rows(db_session, scenes(), water_rows(), AUG_25, AUG_25)

    rows = await stored_water(db_session)
    assert inserted == 1
    assert rows[0].water_area_km2 == 300.0
    assert rows[0].threshold_db is None  # NaN → NULL
    assert len(await stored_scenes(db_session)) == 1


async def test_reload_of_a_range_replaces_its_rows_without_duplicates(db_session):
    await load_rows(db_session, scenes(), water_rows(), AUG_25, AUG_25)
    await load_rows(db_session, scenes(), water_rows(water_km2=500.0), AUG_25, AUG_25)

    rows = await stored_water(db_session)
    assert [row.water_area_km2 for row in rows] == [500.0]
    assert len(await stored_scenes(db_session)) == 1


async def test_reload_keeps_days_outside_the_range(db_session):
    await load_rows(db_session, scenes((AUG_25, AUG_26)), water_rows((AUG_25, AUG_26)), AUG_25, AUG_26)

    await load_rows(db_session, scenes((AUG_26,)), water_rows((AUG_26,), water_km2=1.0), AUG_26, AUG_26)

    assert [row.water_area_km2 for row in await stored_water(db_session)] == [300.0, 1.0]
