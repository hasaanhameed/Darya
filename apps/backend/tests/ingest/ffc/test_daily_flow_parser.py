import datetime as dt
from pathlib import Path

import pytest

from app.ingest.ffc import daily_flow_parser
from app.ingest.ffc.daily_flow_parser import parse_table, read_report

# Three real pages of the 2022 report: the cover, Aug 2022 for the upper Indus, and Jul 2022 for the Jhelum and Marala
EXTRACT = Path(__file__).resolve().parents[2] / "fixtures" / "ffc" / "annual_report_2022_extract.pdf"

HEADINGS = ["DATE", "TIME", "BALLOKI", None, "SIDHNAI", None, "SULEMANKI", None, "ISLAM", None]


def day_row(day, date=None):
    return [date or f"{day:02d}/09/2022", "0600", "35900", "7900", "18600", "2600", "19500", "7800", "8400", "NIL"]


def month_table(headings=HEADINGS, days=30):
    return [headings] + [day_row(day) for day in range(1, days + 1)]


@pytest.fixture(scope="module")
def report():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(daily_flow_parser, "MIN_STATIONS_IN_REPORT", 7)  # the extract holds only 7 stations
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


def test_rejects_a_report_with_too_few_stations():
    with pytest.raises(ValueError, match="found only 7 stations"):
        read_report(EXTRACT)


def test_empty_cell_does_not_shift_the_next_values():
    table = month_table()
    table[1][3] = ""

    rows = parse_table(table)

    assert (rows[0]["inflow_cfs"], rows[0]["outflow_cfs"]) == ("35900", "")
    assert rows[1]["inflow_cfs"] == "18600"


def test_rejects_a_station_without_columns():
    table = [HEADINGS] + [row[:8] + ["", ""] for row in month_table()[1:]]

    with pytest.raises(ValueError, match="islam: expected 2 columns, found 0"):
        parse_table(table)


def test_rejects_unknown_stations():
    with pytest.raises(ValueError, match="no known station"):
        parse_table(month_table(headings=["DATE", "TIME", "SKARDU"] + [None] * 7))


def test_uses_the_row_order_when_a_printed_date_is_mistyped():
    table = month_table()
    table[17] = day_row(17, date="17-Aug 22")

    row = next(row for row in parse_table(table) if row["printed_date"] == "17-Aug 22")

    assert row["observed_on"] == dt.date(2022, 9, 17)


def test_rejects_a_table_with_a_missing_day():
    table = month_table()
    del table[10]

    with pytest.raises(ValueError, match="not consecutive days"):
        parse_table(table)


def test_reads_a_barrage_with_only_upstream_flow():
    headings = ["DATE", "TIME", "SIDHNAI", "SULEMANKI", None, "ISLAM", None]
    table = [headings] + [row[:2] + row[4:5] + row[6:] for row in month_table()[1:]]

    rows = parse_table(table)

    assert rows[0] == {"node_id": "sidhnai", "observed_on": dt.date(2022, 9, 1), "printed_date": "01/09/2022",
                       "reading_time": "0600", "inflow_cfs": "18600"}
    assert (rows[1]["inflow_cfs"], rows[1]["outflow_cfs"]) == ("19500", "7800")
