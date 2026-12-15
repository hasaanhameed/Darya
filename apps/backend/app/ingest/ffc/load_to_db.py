import pandas as pd
from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FfcAnnualPeak


async def load_rows(session: AsyncSession, rows: pd.DataFrame) -> int:
    """Replace everything in ffc_annual_peaks with these rows, in one transaction.

    The table holds only the transcribed peak tables, so it is replaced whole and re-runs are safe.
    Returns the number of rows inserted.
    """
    records = rows.astype(object).where(rows.notna(), None).to_dict("records")  # NaN → NULL

    await session.execute(delete(FfcAnnualPeak))
    if records:
        await session.execute(insert(FfcAnnualPeak).values(records))
    await session.commit()
    return len(records)
