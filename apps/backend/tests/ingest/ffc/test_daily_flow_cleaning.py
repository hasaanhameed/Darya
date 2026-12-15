import datetime as dt

import pandas as pd

from app.ingest.ffc.daily_flow_cleaning import clean_flows


def raw_rows(inflows, outflow="20000", level=None):
    """Consecutive days at one station, shaped like the output of daily_flow_parser.read_report."""
    return pd.DataFrame([
        {
            "node_id": "taunsa", "observed_on": dt.date(2022, 8, 1) + dt.timedelta(days=day), "reading_time": "0600",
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
