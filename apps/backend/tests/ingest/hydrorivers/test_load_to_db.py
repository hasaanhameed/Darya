import geopandas as gpd
import pytest
from geoalchemy2.shape import to_shape
from shapely.geometry import LineString, MultiLineString, MultiPolygon
from sqlalchemy import select

from app.ingest.hydrorivers.load_to_db import load_reaches
from app.models import Reach

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


def built_reaches(length_km=250.0, ids=("test_reach",)):
    """Reaches shaped like the output of reach_builder.build_reaches."""
    line = MultiLineString([LineString([(71.38, 32.43), (70.85, 30.51)])])
    return gpd.GeoDataFrame(
        {
            "id": list(ids), "upstream_node_id": "chashma", "downstream_node_id": "taunsa", "river": "Indus",
            "ends_at": "node", "length_km": length_km, "strip_area_km2": 5000.0, "buffer_km": 10.0,
            "centerline": gpd.GeoSeries([line] * len(ids), crs="EPSG:4326"),
            "strip": gpd.GeoSeries([MultiPolygon([line.buffer(0.1)])] * len(ids), crs="EPSG:4326"),
        },
        geometry="strip",
        crs="EPSG:4326",
    )


async def stored(session, ids=("test_reach",)):
    return (await session.scalars(select(Reach).where(Reach.id.in_(ids)).order_by(Reach.id))).all()


async def test_loads_reaches_with_geometry(db_session):
    inserted = await load_reaches(db_session, built_reaches())

    rows = await stored(db_session)
    assert inserted == 1
    assert rows[0].length_km == 250.0
    assert to_shape(rows[0].strip).geom_type == "MultiPolygon"


async def test_reload_updates_existing_reaches_without_duplicates(db_session):
    await load_reaches(db_session, built_reaches())
    await load_reaches(db_session, built_reaches(length_km=260.0))

    rows = await stored(db_session)
    assert len(rows) == 1
    assert rows[0].length_km == 260.0
