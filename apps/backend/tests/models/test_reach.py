import pytest
from geoalchemy2.shape import from_shape, to_shape
from shapely.geometry import LineString, MultiLineString, MultiPolygon
from sqlalchemy.exc import IntegrityError

from app.models import Reach

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

LINE = MultiLineString([LineString([(71.38, 32.43), (70.85, 30.51)])])


def make_reach(**overrides) -> Reach:
    values = dict(
        id="test_reach",  # not a real reach, so it never clashes with loaded data
        upstream_node_id="chashma",
        downstream_node_id="taunsa",
        river="Indus",
        ends_at="node",
        length_km=250.0,
        strip_area_km2=5000.0,
        buffer_km=10.0,
        centerline=from_shape(LINE, srid=4326),
        strip=from_shape(MultiPolygon([LINE.buffer(0.1)]), srid=4326),
    )
    values.update(overrides)
    return Reach(**values)


async def test_stores_and_returns_geometry(db_session):
    reach = make_reach()
    db_session.add(reach)
    await db_session.flush()
    await db_session.refresh(reach)

    assert to_shape(reach.centerline).equals(LINE)


async def test_rejects_an_unknown_node(db_session):
    db_session.add(make_reach(downstream_node_id="nowhere"))
    with pytest.raises(IntegrityError):
        await db_session.flush()
