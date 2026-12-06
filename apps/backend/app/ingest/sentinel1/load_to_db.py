import datetime as dt

import pandas as pd
from geoalchemy2.shape import from_shape
from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Sentinel1ReachWater, Sentinel1Scene

ROWS_PER_INSERT = 1000  # one multi-row INSERT per batch; row-by-row inserts take minutes over the network
SCENE_COLUMNS = ["scene_id", "platform", "acquired_at", "orbit_direction", "relative_orbit", "footprint"]


async def load_rows(
    session: AsyncSession, scenes: pd.DataFrame, water_rows: pd.DataFrame, start: dt.date, end: dt.date
) -> int:
    """Replace the scenes and water rows acquired on days start..end (UTC) with these, in one transaction.

    Other days are never touched, so the same call serves the history load and later catch-up runs.
    Returns the number of water rows inserted.
    """
    since = dt.datetime.combine(start, dt.time(), dt.UTC)
    until = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), dt.UTC)

    scene_records = [
        {**record, "footprint": from_shape(record["footprint"], srid=4326)}
        for record in scenes[SCENE_COLUMNS].to_dict("records")
    ]
    water_records = water_rows.astype(object).where(water_rows.notna(), None).to_dict("records")  # NaN → NULL

    await session.execute(
        delete(Sentinel1ReachWater).where(
            Sentinel1ReachWater.acquired_at >= since, Sentinel1ReachWater.acquired_at < until
        )
    )
    await session.execute(
        delete(Sentinel1Scene).where(Sentinel1Scene.acquired_at >= since, Sentinel1Scene.acquired_at < until)
    )
    for model, records in [(Sentinel1Scene, scene_records), (Sentinel1ReachWater, water_records)]:
        for first in range(0, len(records), ROWS_PER_INSERT):
            await session.execute(insert(model).values(records[first : first + ROWS_PER_INSERT]))
    await session.commit()
    return len(water_records)
