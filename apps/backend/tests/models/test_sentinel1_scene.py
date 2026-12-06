import datetime as dt

import pytest
from geoalchemy2.shape import from_shape, to_shape
from shapely.geometry import box

from app.models import Sentinel1Scene

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


async def test_stores_a_scene_with_its_footprint(db_session):
    scene = Sentinel1Scene(
        scene_id="TEST_scene",  # not a real scene, so it never clashes with loaded data
        platform="S1A",
        acquired_at=dt.datetime(2022, 8, 25, 1, 16, 42, tzinfo=dt.UTC),
        orbit_direction="DESCENDING",
        relative_orbit=5,
        footprint=from_shape(box(68, 26, 70, 28), srid=4326),
    )
    db_session.add(scene)
    await db_session.flush()
    await db_session.refresh(scene)

    assert to_shape(scene.footprint).equals(box(68, 26, 70, 28))
    assert scene.ingested_at is not None
