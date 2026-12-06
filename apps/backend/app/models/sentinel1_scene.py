import datetime as dt

from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Sentinel1Scene(Base):
    """One Sentinel-1 image (a slice of a pass) over the study area, from Earth Engine (ADR-027)."""

    __tablename__ = "sentinel1_scenes"

    scene_id: Mapped[str] = mapped_column(primary_key=True)  # Earth Engine system:index, the ESA product name
    platform: Mapped[str]  # "S1A", "S1C", "S1D"
    acquired_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))  # start of the image, UTC
    orbit_direction: Mapped[str]  # "ASCENDING" or "DESCENDING"
    relative_orbit: Mapped[int]
    footprint: Mapped[WKBElement] = mapped_column(Geometry("POLYGON", srid=4326))
    ingested_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
