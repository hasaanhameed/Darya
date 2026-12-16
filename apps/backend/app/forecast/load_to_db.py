import pandas as pd
from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FfcDailyFlow, Forecast, ForecastSkill

ROWS_PER_INSERT = 2000  # asyncpg allows at most 32,767 parameters in one statement

FORECAST_COLUMNS = ["node_id", "issued_on", "lead_days", "target_on", "model", "flow_cfs", "low_cfs", "high_cfs",
                    "trained_without_season"]
SKILL_COLUMNS = ["node_id", "lead_days", "served_pnse", "ridge_pnse", "seasons", "seasons_with_ridge", "days",
                 "range_coverage", "flood_days", "flood_range_coverage"]


async def read_ffc_flows(session: AsyncSession) -> pd.DataFrame:
    """Every FFC daily flow row, with its flags."""
    result = await session.execute(select(
        FfcDailyFlow.node_id, FfcDailyFlow.observed_on, FfcDailyFlow.inflow_cfs, FfcDailyFlow.outflow_cfs,
        FfcDailyFlow.level_ft, FfcDailyFlow.flags))
    return pd.DataFrame(result.all(), columns=["node_id", "observed_on", "inflow_cfs", "outflow_cfs", "level_ft",
                                               "flags"])


def to_records(frame: pd.DataFrame) -> list[dict]:
    return frame.astype(object).where(frame.notna(), None).to_dict("records")  # NaN → NULL


async def load_forecasts(session: AsyncSession, forecasts: pd.DataFrame, skill: pd.DataFrame) -> int:
    """Replace everything in forecasts and forecast_skill with these rows, in one transaction.

    Both tables hold only the output of one build, so they are replaced whole and re-runs are safe.
    Returns the number of forecast rows inserted.
    """
    forecast_records = to_records(forecasts.rename(columns={"season": "trained_without_season"})[FORECAST_COLUMNS])
    await session.execute(delete(Forecast))
    await session.execute(delete(ForecastSkill))
    for start in range(0, len(forecast_records), ROWS_PER_INSERT):
        await session.execute(insert(Forecast).values(forecast_records[start:start + ROWS_PER_INSERT]))
    await session.execute(insert(ForecastSkill).values(to_records(skill[SKILL_COLUMNS])))
    await session.commit()
    return len(forecast_records)
