from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Reach(Base):
    """The river between two connected nodes, widened into a strip (ADR-025). Built from HydroRIVERS."""

    __tablename__ = "reaches"

    id: Mapped[str] = mapped_column(primary_key=True)  # "<upstream>_<downstream>", e.g. "chashma_taunsa"
    upstream_node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    downstream_node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    river: Mapped[str]
    ends_at: Mapped[str]  # "node", or "confluence" where a tributary joins a bigger river first
    length_km: Mapped[float]
    strip_area_km2: Mapped[float]
    buffer_km: Mapped[float]  # strip width on each side of the river
    centerline: Mapped[WKBElement] = mapped_column(Geometry("MULTILINESTRING", srid=4326))
    strip: Mapped[WKBElement] = mapped_column(Geometry("MULTIPOLYGON", srid=4326))
