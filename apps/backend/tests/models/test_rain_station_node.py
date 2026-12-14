import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models import RainStation, RainStationNode

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

STATION_ID = "test_station_x"  # not a real station, so it never clashes with loaded data


async def add_station(db_session) -> None:
    db_session.add(RainStation(id=STATION_ID, name="Test Station X", pmd_name="TEST STATION X", basin="indus"))
    await db_session.flush()


async def test_rejects_duplicate_link(db_session):
    await add_station(db_session)
    db_session.add(RainStationNode(station_id=STATION_ID, node_id="tarbela", area_type="local"))
    await db_session.flush()

    db_session.add(RainStationNode(station_id=STATION_ID, node_id="tarbela", area_type="local"))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_rejects_unknown_node(db_session):
    await add_station(db_session)
    db_session.add(RainStationNode(station_id=STATION_ID, node_id="not_a_node", area_type="local"))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_links_are_deleted_with_their_station(db_session):
    await add_station(db_session)
    db_session.add(RainStationNode(station_id=STATION_ID, node_id="tarbela", area_type="catchment"))
    await db_session.flush()

    await db_session.execute(delete(RainStation).where(RainStation.id == STATION_ID))

    links = await db_session.scalar(select(func.count()).select_from(RainStationNode).where(RainStationNode.station_id == STATION_ID))
    assert links == 0
