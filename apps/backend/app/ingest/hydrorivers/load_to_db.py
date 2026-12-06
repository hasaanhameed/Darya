import geopandas as gpd
from geoalchemy2.shape import from_shape
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Reach

COLUMNS = [
    "id", "upstream_node_id", "downstream_node_id", "river", "ends_at", "length_km", "strip_area_km2",
    "buffer_km", "centerline", "strip",
]


async def load_reaches(session: AsyncSession, reaches: gpd.GeoDataFrame) -> int:
    """Insert these reaches, or update them in place if their id exists, in one transaction.

    Updating (rather than deleting and re-inserting) keeps rows in other tables that point at a reach,
    such as its Sentinel-1 water areas. Returns the number of reaches written.
    """
    records = [
        {
            **{column: row[column] for column in COLUMNS},
            "centerline": from_shape(row["centerline"], srid=4326),
            "strip": from_shape(row["strip"], srid=4326),
        }
        for row in reaches[COLUMNS].to_dict("records")
    ]
    if not records:
        return 0

    statement = insert(Reach).values(records)
    statement = statement.on_conflict_do_update(
        index_elements=[Reach.id],
        set_={column: statement.excluded[column] for column in COLUMNS if column != "id"},
    )
    await session.execute(statement)
    await session.commit()
    return len(records)
