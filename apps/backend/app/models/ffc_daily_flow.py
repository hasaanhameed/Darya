import datetime as dt

from sqlalchemy import ARRAY, DateTime, ForeignKey, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class FfcDailyFlow(Base):
    """One flood-season day of measured flow at one node, from an FFC Annual Flood Report (ADR-052)."""

    __tablename__ = "ffc_daily_flows"
    __table_args__ = (UniqueConstraint("node_id", "observed_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    observed_on: Mapped[dt.date]  # the date as printed; at the WAPDA dams it is one day later than WAPDA's date
    reading_time: Mapped[dt.time | None]  # local time (PKT) as printed, e.g. 06:00

    level_ft: Mapped[float | None]  # reservoirs only
    inflow_cfs: Mapped[float | None]  # the "U/S" column, or the single flow value at Nowshera
    outflow_cfs: Mapped[float | None]  # the "D/S" column

    # Quality notes, e.g. "suspect_inflow_cfs". See docs/DATA.md for what each means.
    flags: Mapped[list[str]] = mapped_column(ARRAY(String), server_default=text("'{}'"))

    source_file: Mapped[str]
    page: Mapped[int]  # page of the PDF file, counted from 1 (not the printed page number)
    ingested_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
