import datetime as dt

import pandas as pd
import pytest
from sqlalchemy import select

from app.ingest.ffc.load_daily_flows import load_rows
from app.models import FfcDailyFlow

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

REPORT = "test_report.pdf"  # not a real report, and 1900 dates, so tests never touch loaded data


def clean_rows(inflow_cfs=375800.0, source_file=REPORT, year=1900):
    """Two days shaped like the output of daily_flow_cleaning.clean_flows."""
    return pd.DataFrame([
        {
            "node_id": "taunsa", "observed_on": dt.date(year, 8, day), "reading_time": dt.time(6, 0),
            "level_ft": float("nan"), "inflow_cfs": inflow_cfs, "outflow_cfs": 0.0, "flags": ["suspect_outflow_cfs"],
            "source_file": source_file, "page": 161,
        }
        for day in (1, 2)
    ])


async def stored(session, source_file=REPORT):
    return (await session.scalars(
        select(FfcDailyFlow).where(FfcDailyFlow.source_file == source_file).order_by(FfcDailyFlow.observed_on)
    )).all()


async def test_loads_rows_with_missing_values_as_null(db_session):
    inserted = await load_rows(db_session, clean_rows())

    rows = await stored(db_session)
    assert inserted == len(rows) == 2
    assert (rows[0].inflow_cfs, rows[0].outflow_cfs, rows[0].level_ft) == (375800.0, 0.0, None)
    assert (rows[0].reading_time, rows[0].flags) == (dt.time(6, 0), ["suspect_outflow_cfs"])


async def test_reload_replaces_rows_without_duplicates(db_session):
    await load_rows(db_session, clean_rows())
    await load_rows(db_session, clean_rows(inflow_cfs=1000.0))

    assert [row.inflow_cfs for row in await stored(db_session)] == [1000.0, 1000.0]


async def test_reload_leaves_other_reports_untouched(db_session):
    await load_rows(db_session, clean_rows(source_file="other_report.pdf", year=1901))

    await load_rows(db_session, clean_rows())

    assert len(await stored(db_session, "other_report.pdf")) == 2
