import datetime as dt

from sqlalchemy import ARRAY, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Sentinel1ReachWater(Base):
    """Water and flooded area inside one reach strip on one Sentinel-1 pass (ADR-019, ADR-027)."""

    __tablename__ = "sentinel1_reach_water"
    __table_args__ = (
        UniqueConstraint("reach_id", "pass_id"),
        Index("ix_sentinel1_reach_water_reach_id_acquired_at", "reach_id", "acquired_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reach_id: Mapped[str] = mapped_column(ForeignKey("reaches.id"))
    pass_id: Mapped[str]  # "<platform>_<UTC day>_<relative orbit>", e.g. "S1A_20220825_005"
    acquired_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))  # start of the pass, UTC
    scene_ids: Mapped[list[str]] = mapped_column(ARRAY(String))  # the images mosaicked for this pass
    covered_fraction: Mapped[float]  # share of the strip the pass saw (0–1)
    valid_area_km2: Mapped[float]
    water_area_km2: Mapped[float]  # all water seen, including the normal river
    permanent_water_km2: Mapped[float]  # normal water (JRC seasonality ≥ 10 months) inside the seen part
    flood_area_km2: Mapped[float]  # water outside the normal water
    threshold_db: Mapped[float | None]  # VV threshold used; empty when the pass had no valid pixels
    method_version: Mapped[str]  # e.g. "edge_otsu_v1"

    # Quality notes, e.g. "partial_coverage". See docs/DATA.md for what each means.
    flags: Mapped[list[str]] = mapped_column(ARRAY(String), server_default=text("'{}'"))

    ingested_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
