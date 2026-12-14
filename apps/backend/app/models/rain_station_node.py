from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RainStationNode(Base):
    """A PMD rain station whose rain drains to a node (ADR-049). Recomputed by scripts/link_pmd_stations.py."""

    __tablename__ = "rain_station_nodes"
    __table_args__ = (UniqueConstraint("station_id", "node_id", "area_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # links go with their station when ingest_pmd replaces rain_stations; re-run the link script after it
    station_id: Mapped[str] = mapped_column(ForeignKey("rain_stations.id", ondelete="CASCADE"))
    node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    # "catchment": in the node's full catchment; "local": between the node and the next nodes upstream
    area_type: Mapped[str]
