import pandas as pd
from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FfcDailyFlow

ROWS_PER_INSERT = 1000  # one multi-row INSERT per batch; row-by-row inserts take minutes over the network


async def load_rows(session: AsyncSession, rows: pd.DataFrame) -> int:
    """Replace the rows of these rows' report(s) in ffc_daily_flows, in one transaction.

    Rows from other reports are never touched. Returns the number of rows inserted.
    """
    source_files = rows["source_file"].unique().tolist()
    records = rows.astype(object).where(rows.notna(), None).to_dict("records")  # NaN → NULL

    await session.execute(delete(FfcDailyFlow).where(FfcDailyFlow.source_file.in_(source_files)))
    for first in range(0, len(records), ROWS_PER_INSERT):
        await session.execute(insert(FfcDailyFlow).values(records[first : first + ROWS_PER_INSERT]))
    await session.commit()
    return len(records)
