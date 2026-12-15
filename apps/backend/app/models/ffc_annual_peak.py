import datetime as dt

from sqlalchemy import ARRAY, DateTime, ForeignKey, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class FfcAnnualPeak(Base):
    """A node's highest flow in a year, from an FFC annual report's peak table (ADR-050).

    One row per node and year. Most years appear in both the 2023 and 2025 reports; the kept copy
    is chosen in app/ingest/ffc/cleaning.py, and `report_edition` says which report it came from.
    """

    __tablename__ = "ffc_annual_peaks"
    __table_args__ = (UniqueConstraint("node_id", "year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[str] = mapped_column(ForeignKey("nodes.id"))
    year: Mapped[int]
    peak_cfs: Mapped[float | None]  # whether this is inflow or outflow isn't stated in the tables
    peak_on: Mapped[dt.date | None]
    peak_raw: Mapped[str]  # the value exactly as written, e.g. "4,72,303"
    date_raw: Mapped[str]  # the date exactly as written, e.g. "13-8-13" or "26-7"
    report_edition: Mapped[str]  # which annual report the value came from, e.g. "2025"

    # Quality notes, e.g. "editions_differ". See docs/DATA.md for what each means.
    flags: Mapped[list[str]] = mapped_column(ARRAY(String), server_default=text("'{}'"))

    source_file: Mapped[str]
    source_page: Mapped[int]  # PDF page number, counted from 1
    ingested_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
