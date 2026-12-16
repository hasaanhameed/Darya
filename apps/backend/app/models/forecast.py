import datetime as dt

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Forecast(Base):
    """One forecast of a node's daily inflow, issued on the morning of `issued_on` for `target_on` (ADR-053).

    Built by `scripts.build_forecasts`. Every row is out of sample: the season it is for was left out of training.
    """

    __tablename__ = "forecasts"
    __table_args__ = (UniqueConstraint("node_id", "issued_on", "lead_days"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    issued_on: Mapped[dt.date]  # issued at 08:00 PKT (03:00 UTC) on this day, from data up to the day before
    lead_days: Mapped[int]  # 1 = the issue day itself, 2 = the day after, 3 = the day after that
    target_on: Mapped[dt.date]
    model: Mapped[str]  # "graph_ridge", or "persistence" where the ridge did not beat it on the training seasons
    flow_cfs: Mapped[float]
    low_cfs: Mapped[float]  # 80% range, from held-out errors on the training seasons
    high_cfs: Mapped[float]
    trained_without_season: Mapped[int]  # the flood season left out of training (the target's season)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastSkill(Base):
    """Measured skill of the served forecasts at one node and lead, over every held-out flood season (ADR-053)."""

    __tablename__ = "forecast_skill"
    __table_args__ = (UniqueConstraint("node_id", "lead_days"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    lead_days: Mapped[int]
    served_pnse: Mapped[float]  # 1 - SSE(served) / SSE(persistence); 0 = as good as persistence
    ridge_pnse: Mapped[float]  # the ridge alone in every season (the benchmark's leaderboard figure)
    seasons: Mapped[int]
    seasons_with_ridge: Mapped[int]  # seasons where the ridge was served rather than persistence
    days: Mapped[int]
    range_coverage: Mapped[float]  # share of days inside the 80% range
    flood_days: Mapped[int]  # days at or above the site's FFC Low limit
    flood_range_coverage: Mapped[float | None]
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
