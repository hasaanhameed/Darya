import pandas as pd

from app.ingest.ffc.cleaning import clean_rows
from app.ingest.ffc.peaks_reader import add_numbers_and_dates

EDGES = pd.DataFrame(
    {
        "upstream_node_id": ["tarbela", "ghazi_barotha", "mangla"],
        "downstream_node_id": ["ghazi_barotha", "jinnah", "rasul"],
    }
)


def peak(node_id, peak_raw, date_raw, year=2013, edition="2025"):
    return {
        "node_id": node_id, "year": year, "peak_raw": peak_raw, "date_raw": date_raw, "report_edition": edition,
        "source_file": "Flood-Report-2025.pdf", "source_page": 72,
    }


def clean(*peaks) -> pd.DataFrame:
    """Every row with its flags and `kept` column (the review frame)."""
    _, reviewed = clean_rows(add_numbers_and_dates(pd.DataFrame(peaks)), EDGES)
    return reviewed


def kept(*peaks) -> pd.DataFrame:
    rows, _ = clean_rows(add_numbers_and_dates(pd.DataFrame(peaks)), EDGES)
    return rows


def flags_of(rows, node_id, edition="2025"):
    return rows[(rows["node_id"] == node_id) & (rows["report_edition"] == edition)]["flags"].iloc[0]


def test_a_clean_peak_has_no_flags():
    rows = clean(peak("tarbela", "3,38,100", "14-8-13"))
    assert flags_of(rows, "tarbela") == []
    assert rows["peak_cfs"].iloc[0] == 338100


def test_no_reading_is_flagged():
    assert "no_reading" in flags_of(clean(peak("tarbela", "NR", "")), "tarbela")


def test_odd_digit_grouping_is_flagged_and_kept_as_written():
    rows = clean(peak("tarbela", "5,28,68", "02-8-13"))
    assert "odd_digit_grouping" in flags_of(rows, "tarbela")
    assert rows["peak_raw"].iloc[0] == "5,28,68"


def test_unreadable_date_is_flagged():
    assert "date_unreadable" in flags_of(clean(peak("tarbela", "1,00,700", "8-712")), "tarbela")


def test_date_in_another_year_is_flagged():
    assert "date_year_mismatch" in flags_of(clean(peak("tarbela", "3,38,100", "14-8-14")), "tarbela")


def test_peak_outside_june_to_october_is_flagged():
    assert "date_outside_monsoon" in flags_of(clean(peak("tarbela", "43,300", "21-3-13")), "tarbela")


def test_editions_that_disagree_are_both_flagged():
    rows = clean(peak("tarbela", "419600", "26-8-13", edition="2023"), peak("tarbela", "4,50,000", "26-8-13"))
    assert "editions_differ" in flags_of(rows, "tarbela", "2023")
    assert "editions_differ" in flags_of(rows, "tarbela", "2025")


def test_editions_within_one_percent_are_not_flagged():
    rows = clean(peak("tarbela", "419600", "26-8-13", edition="2023"), peak("tarbela", "418,600", "26-8-13"))
    assert flags_of(rows, "tarbela", "2025") == []


def test_a_broken_value_is_not_counted_as_a_disagreement():
    rows = clean(peak("tarbela", "528,698", "02-8-13", edition="2023"), peak("tarbela", "5,28,68", "02-8-13"))
    assert "editions_differ" not in flags_of(rows, "tarbela", "2023")


# --- one row per node and year ---


def test_one_row_is_kept_per_node_and_year():
    rows = kept(peak("tarbela", "419600", "26-8-13", edition="2023"), peak("tarbela", "418,600", "26-8-13"))
    assert len(rows) == 1


def test_newer_edition_is_kept_when_both_agree():
    rows = kept(peak("tarbela", "419600", "26-8-13", edition="2023"), peak("tarbela", "418,600", "26-8-13"))
    assert rows["report_edition"].iloc[0] == "2025"
    assert rows["flags"].iloc[0] == []


def test_good_value_is_kept_over_a_broken_one():
    rows = kept(peak("tarbela", "528,698", "02-8-13", edition="2023"), peak("tarbela", "5,28,68", "02-8-13"))
    assert rows["report_edition"].iloc[0] == "2023"
    assert rows["peak_cfs"].iloc[0] == 528698


def test_disagreeing_year_keeps_the_newer_edition_flagged():
    rows = kept(peak("tarbela", "419600", "26-8-13", edition="2023"), peak("tarbela", "4,50,000", "26-8-13"))
    assert rows["report_edition"].iloc[0] == "2025"
    assert "editions_differ" in rows["flags"].iloc[0]


def test_year_in_only_one_edition_is_kept():
    rows = kept(peak("tarbela", "382,700", "17-08-13"))
    assert len(rows) == 1


def test_peak_far_above_upstream_flags_both_rows():
    rows = clean(peak("mangla", "7,200", "12-8-13"), peak("rasul", "1,31,300", "16-9-13"))
    assert "suspect_vs_upstream" in flags_of(rows, "mangla")
    assert "suspect_vs_upstream" in flags_of(rows, "rasul")


def test_upstream_search_skips_nodes_without_a_value():
    # Ghazi Barotha has no FFC value, so Jinnah is compared with Tarbela above it
    rows = clean(peak("tarbela", "1,00,000", "14-8-13"), peak("jinnah", "4,72,303", "13-8-13"))
    assert "suspect_vs_upstream" in flags_of(rows, "jinnah")


def test_peak_within_three_times_upstream_is_not_flagged():
    rows = clean(peak("tarbela", "3,38,100", "14-8-13"), peak("jinnah", "4,72,303", "13-8-13"))
    assert flags_of(rows, "jinnah") == []
