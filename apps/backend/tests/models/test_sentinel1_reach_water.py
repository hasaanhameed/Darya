import datetime as dt

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Sentinel1ReachWater

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


def make_row(**overrides) -> Sentinel1ReachWater:
    values = dict(
        reach_id="taunsa_guddu",
        pass_id="TEST_20220825_005",  # not a real pass, so it never clashes with loaded data
        acquired_at=dt.datetime(2022, 8, 25, 1, 16, 42, tzinfo=dt.UTC),
        scene_ids=["S1A_slice_1"],
        covered_fraction=0.95,
        valid_area_km2=950.0,
        water_area_km2=300.0,
        permanent_water_km2=50.0,
        flood_area_km2=260.0,
        threshold_db=-18.5,
        method_version="edge_otsu_v1",
    )
    values.update(overrides)
    return Sentinel1ReachWater(**values)


async def test_rejects_duplicate_reach_and_pass(db_session):
    db_session.add(make_row())
    await db_session.flush()

    db_session.add(make_row(water_area_km2=1.0))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_rejects_an_unknown_reach(db_session):
    db_session.add(make_row(reach_id="nowhere"))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_flags_default_to_empty_and_threshold_may_be_missing(db_session):
    row = make_row(threshold_db=None)
    db_session.add(row)
    await db_session.flush()
    await db_session.refresh(row)

    assert row.flags == []
    assert row.ingested_at is not None
