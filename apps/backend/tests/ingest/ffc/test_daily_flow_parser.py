import datetime as dt
from pathlib import Path

import pytest

from app.ingest.ffc.daily_flow_parser import parse_table, read_report

# Three real pages of the 2022 report: the cover, Aug 2022 for the upper Indus, and Jul 2022 for the Jhelum and Marala
EXTRACT = Path(__file__).resolve().parents[2] / "fixtures" / "ffc" / "annual_report_2022_extract.pdf"

HEADING = [["DATE", "TIME", "BALLOKI", None, "SIDHNAI", None, "SULEMANKI", None, "ISLAM", None]]
DAY = ["01/09/2022", "0600", "35900", "7900", "18600", "2600", "19500", "7800", "8400", "NIL"]


@pytest.fixture(scope="module")
def report():
    return read_report(EXTRACT)


def reading(report, node_id, day):
    return report[(report["node_id"] == node_id) & (report["observed_on"] == day)].iloc[0]


def test_reads_every_station_and_day_and_skips_other_pages(report):
    assert report.groupby("node_id").size().to_dict() == {
        "tarbela": 31, "nowshera": 31, "jinnah": 31, "chashma": 31, "mangla": 31, "rasul": 31, "marala": 31,
    }
    assert set(report["page"]) == {2, 3}


def test_keeps_each_value_on_its_printed_date(report):
    # plain text extraction puts 375800 beside 02/08 and 287300 beside 02/08
    assert reading(report, "chashma", dt.date(2022, 8, 1))["inflow_cfs"] == "375800"
    assert reading(report, "jinnah", dt.date(2022, 8, 1))["inflow_cfs"] == "287300"
    assert reading(report, "chashma", dt.date(2022, 8, 31))["outflow_cfs"] == "470800"


def test_reads_reservoir_level_and_reading_time(report):
    row = reading(report, "tarbela", dt.date(2022, 8, 1))

    assert (row["level_ft"], row["inflow_cfs"], row["outflow_cfs"]) == ("1531.00", "297000", "243000")
    assert row["reading_time"] == "0600"


def test_reads_the_single_nowshera_value_as_inflow(report):
    row = reading(report, "nowshera", dt.date(2022, 8, 1))

    assert row["inflow_cfs"] == "75100"
    assert row[["level_ft", "outflow_cfs"]].isna().all()


def test_empty_cell_does_not_shift_the_next_values():
    rows = parse_table(HEADING + [DAY[:3] + [""] + DAY[4:]])

    assert (rows[0]["inflow_cfs"], rows[0]["outflow_cfs"]) == ("35900", "")
    assert rows[1]["inflow_cfs"] == "18600"


def test_rejects_a_row_with_a_missing_cell():
    with pytest.raises(ValueError, match="expected 10 cells, found 9"):
        parse_table(HEADING + [DAY[:-1]])


def test_rejects_unknown_stations():
    with pytest.raises(ValueError, match="unknown station heading"):
        parse_table([["DATE", "TIME", "SKARDU"], DAY])
