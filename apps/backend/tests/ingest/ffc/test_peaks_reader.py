import datetime as dt

import pytest

from app.ingest.ffc.peaks_reader import has_valid_grouping, is_no_reading, parse_peak, parse_peak_date


@pytest.mark.parametrize("raw", ["4,72,303", "10,86,460", "1,036,673", "336,461", "278000", "7,200"])
def test_valid_groupings_are_accepted(raw):
    assert has_valid_grouping(raw)


@pytest.mark.parametrize("raw", ["34,0864", "45,3570", "9,69,00", "5,28,68", "236,10", "19,3,045"])
def test_impossible_groupings_are_rejected(raw):
    assert not has_valid_grouping(raw)


def test_south_asian_grouping_parses_to_cusecs():
    assert parse_peak("4,72,303") == 472303


def test_odd_grouping_keeps_its_digits():
    assert parse_peak("34,0864") == 340864


@pytest.mark.parametrize("raw", ["NR", "", "---"])
def test_no_reading_gives_no_value(raw):
    assert is_no_reading(raw)
    assert parse_peak(raw) is None


def test_text_that_is_not_a_number_raises():
    with pytest.raises(ValueError):
        parse_peak("4,72,3O3")


@pytest.mark.parametrize(
    ("raw", "column_year", "expected"),
    [
        ("13-8-13", 2013, dt.date(2013, 8, 13)),
        ("30-7-2010", 2010, dt.date(2010, 7, 30)),
        ("17-08-25", 2025, dt.date(2025, 8, 17)),
        ("26-7", 2015, dt.date(2015, 7, 26)),  # no year: the column's year
        ("11- 7", 2016, dt.date(2016, 7, 11)),  # stray space
    ],
)
def test_date_variants_parse(raw, column_year, expected):
    assert parse_peak_date(raw, column_year) == expected


@pytest.mark.parametrize("raw", ["NR", "", "8-712", "31-9-12"])
def test_unreadable_dates_give_none(raw):
    assert parse_peak_date(raw, 2012) is None
