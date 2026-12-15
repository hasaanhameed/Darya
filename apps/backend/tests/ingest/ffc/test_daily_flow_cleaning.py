import datetime as dt

import pandas as pd
import pytest

from app.ingest.ffc.daily_flow_cleaning import clean_flows


def raw_rows(inflows, outflow="20000", level=None, node_id="taunsa"):
    """Consecutive days at one station, shaped like the output of daily_flow_parser.read_report."""
    return pd.DataFrame([
        {
            "node_id": node_id, "observed_on": dt.date(2022, 8, 1) + dt.timedelta(days=day),
            "printed_date": f"{day + 1:02d}/08/2022", "reading_time": "0600",
            "level_ft": level, "inflow_cfs": inflow, "outflow_cfs": outflow, "source_file": "report.pdf", "page": 161,
        }
        for day, inflow in enumerate(inflows)
    ])


def test_converts_text_to_numbers_and_time():
    row = clean_flows(raw_rows(["287300"], level="1531.00")).iloc[0]

    assert (row["inflow_cfs"], row["level_ft"], row["reading_time"]) == (287300, 1531.0, dt.time(6, 0))
    assert row["flags"] == []


def test_nil_means_zero_flow():
    row = clean_flows(raw_rows(["9000"], outflow="NIL")).iloc[0]

    assert row["outflow_cfs"] == 0
    assert row["flags"] == []


def test_empty_cell_stays_empty_without_a_flag():
    row = clean_flows(raw_rows([""])).iloc[0]

    assert pd.isna(row["inflow_cfs"])
    assert row["flags"] == []


def test_flags_text_that_is_not_a_number():
    row = clean_flows(raw_rows(["12.34.5"])).iloc[0]

    assert pd.isna(row["inflow_cfs"])
    assert row["flags"] == ["not_numeric_inflow_cfs"]


def test_flags_a_value_far_from_its_neighbours_without_changing_it():
    rows = clean_flows(raw_rows(["200000", "210000", "21000", "205000", "208000"]))

    assert rows["inflow_cfs"].tolist() == [200000, 210000, 21000, 205000, 208000]
    assert rows["flags"].tolist() == [[], [], ["suspect_inflow_cfs"], [], []]


def test_keeps_the_first_of_two_rows_for_the_same_day():
    raw = pd.concat([raw_rows(["9000"]), raw_rows(["8000"])])

    rows = clean_flows(raw)

    assert rows["inflow_cfs"].tolist() == [9000]
    assert rows["flags"].tolist() == [["duplicate_day"]]


def test_drops_a_repeated_page_with_the_same_values_without_a_flag():
    rows = clean_flows(pd.concat([raw_rows(["9000"]), raw_rows(["9000"])]))

    assert rows["flags"].tolist() == [[]]


@pytest.mark.parametrize("text", ["-", "NR", "Not Received"])
def test_no_reading_is_empty_without_a_flag(text):
    row = clean_flows(raw_rows([text])).iloc[0]

    assert pd.isna(row["inflow_cfs"])
    assert row["flags"] == []


def test_flags_a_date_that_disagrees_with_the_row_order():
    raw = raw_rows(["9000"]).assign(printed_date="1-Jul 22")

    row = clean_flows(raw).iloc[0]

    assert row["observed_on"] == dt.date(2022, 8, 1)
    assert row["flags"] == ["date_from_row_order"]


def test_does_not_flag_a_flood_seen_in_both_inflow_and_outflow():
    raw = raw_rows(["90000", "95000", "562800", "91000", "90000"])
    raw["outflow_cfs"] = ["70000", "75000", "559800", "71000", "70000"]

    assert clean_flows(raw)["flags"].tolist() == [[], [], [], [], []]


def test_flags_both_columns_when_one_station_repeats_another():
    inflows = [str(50000 + 1000 * day) for day in range(31)]
    khanki = raw_rows(inflows, outflow="NIL", node_id="khanki")
    panjnad = raw_rows(["10600"] * 31, node_id="panjnad").assign(outflow_cfs=inflows)

    rows = clean_flows(pd.concat([khanki, panjnad]))

    flags = rows.groupby("node_id")["flags"].first()
    assert flags["khanki"] == ["copied_inflow_cfs"]
    assert "copied_outflow_cfs" in flags["panjnad"]
