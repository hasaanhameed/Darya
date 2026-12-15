"""Read the hand transcription of the FFC annual peak tables (ADR-050).

The PDF text layer of these tables is scrambled (values shift rows), so the values were copied
from the page images into a CSV, exactly as written. This module turns that text into numbers
and dates. It never corrects anything: odd values are flagged later, in cleaning.py.
"""

import datetime as dt
import re
from pathlib import Path

import pandas as pd

# "NR" (no reading), dashes, or an empty cell
NO_READING_PATTERN = re.compile(r"^(NR|-*)$", re.IGNORECASE)

# Digit groupings that are valid as written: plain digits, Western (1,036,673) or South Asian (10,86,460)
VALID_GROUPING_PATTERNS = [
    re.compile(r"^\d+$"),
    re.compile(r"^\d{1,3}(,\d{3})+$"),
    re.compile(r"^\d{1,2}(,\d{2})*,\d{3}$"),
]


def read_transcription(path: Path) -> pd.DataFrame:
    """The transcription CSV, with every value kept as text exactly as written."""
    rows = pd.read_csv(path, dtype=str, keep_default_na=False)
    return rows.assign(year=rows["year"].astype(int), source_page=rows["source_page"].astype(int))


def is_no_reading(peak_raw: str) -> bool:
    return bool(NO_READING_PATTERN.match(peak_raw.strip()))


def has_valid_grouping(peak_raw: str) -> bool:
    """False for commas in impossible places, e.g. "34,0864" or a cut-off "5,28,68"."""
    return any(pattern.match(peak_raw.strip()) for pattern in VALID_GROUPING_PATTERNS)


def parse_peak(peak_raw: str) -> float | None:
    """The digits of a peak as a number of cusecs, or None for no reading.

    Odd groupings still give their digits ("34,0864" → 340864), so the value stays as written.
    Text that isn't digits and commas is a transcription mistake and raises ValueError.
    """
    text = peak_raw.strip()
    if is_no_reading(text):
        return None
    digits = text.replace(",", "")
    if not digits.isdigit():
        raise ValueError(f"Peak value is not digits and commas: {peak_raw!r}")
    return float(digits)


def parse_peak_date(date_raw: str, column_year: int) -> dt.date | None:
    """The peak date from "d-m-yy", "d-m-yyyy" or "d-m" (the column's year), or None if unreadable.

    Spaces are ignored ("11- 7"). A two-digit year is in the 2000s, because the tables we read start in 2010.
    """
    parts = date_raw.replace(" ", "").split("-")
    if len(parts) not in (2, 3) or not all(part.isdigit() for part in parts):
        return None
    day, month = int(parts[0]), int(parts[1])
    year = column_year if len(parts) == 2 else int(parts[2])
    if year < 100:
        year += 2000
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def add_numbers_and_dates(rows: pd.DataFrame) -> pd.DataFrame:
    """Add `peak_cfs` and `peak_on` columns parsed from `peak_raw` and `date_raw`."""
    peak_cfs = rows["peak_raw"].map(parse_peak)
    peak_on = [parse_peak_date(date_raw, year) for date_raw, year in zip(rows["date_raw"], rows["year"])]
    return rows.assign(peak_cfs=peak_cfs.astype(float), peak_on=peak_on)
