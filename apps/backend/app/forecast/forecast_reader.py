"""Read stored forecasts and their measured skill (written by scripts.build_forecasts)."""

import datetime as dt

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.forecast.graph_ridge import MODEL_NAME, PERSISTENCE_NAME
from app.models import Forecast, ForecastSkill

MODEL_DESCRIPTIONS = {
    MODEL_NAME: "Ridge regression on this site's and its upstream gauges' last 7 days of flow",
    PERSISTENCE_NAME: "No change from the last reading (the ridge did not beat this here on past seasons)",
}
FORECAST_COLUMNS = ["node_id", "issued_on", "lead_days", "target_on", "model", "flow_cfs", "low_cfs", "high_cfs"]
SKILL_COLUMNS = ["node_id", "lead_days", "served_pnse", "seasons", "days", "range_coverage", "flood_range_coverage"]


async def read_forecasts(session: AsyncSession, first_issue: dt.date, last_issue: dt.date) -> pd.DataFrame:
    """Every forecast issued on a morning from `first_issue` to `last_issue`, ordered by node, issue day and lead."""
    result = await session.execute(
        select(*(getattr(Forecast, c) for c in FORECAST_COLUMNS))
        .where(Forecast.issued_on.between(first_issue, last_issue))
        .order_by(Forecast.node_id, Forecast.issued_on, Forecast.lead_days))
    return pd.DataFrame(result.all(), columns=FORECAST_COLUMNS)


async def read_skill(session: AsyncSession) -> pd.DataFrame:
    result = await session.execute(
        select(*(getattr(ForecastSkill, c) for c in SKILL_COLUMNS))
        .order_by(ForecastSkill.node_id, ForecastSkill.lead_days))
    return pd.DataFrame(result.all(), columns=SKILL_COLUMNS)
