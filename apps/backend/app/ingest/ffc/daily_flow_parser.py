"""Read the "Major Rivers Flow Data" tables of an FFC Annual Flood Report (ADR-051, ADR-052).

Each page holds one month (or its first half) for a group of stations: a row per day, in date order,
with the station names as headings over their columns. Values are returned as text, exactly as printed.
"""

import datetime as dt
import re
from collections import Counter
from pathlib import Path

import pandas as pd
import pdfplumber

RESERVOIR = ["level_ft", "inflow_cfs", "outflow_cfs"]
BARRAGE = ["inflow_cfs", "outflow_cfs"]
RIVER_GAUGE = ["inflow_cfs"]  # one flow value, with no upstream/downstream side

# Station name as printed in the headings (capitals, no spaces) → node id and its columns, left to right.
# It includes the reports' other spellings, and names whose last letter falls in another cell ("QADIRABA", "NOWSHER").
STATIONS = {
    "TARBELA": ("tarbela", RESERVOIR),
    "NOWSHER": ("nowshera", RIVER_GAUGE),
    "KALABAGH": ("jinnah", BARRAGE),
    "CHASHMA": ("chashma", RESERVOIR),
    "TAUNSA": ("taunsa", BARRAGE),
    "GUDDU": ("guddu", BARRAGE),
    "SUKKUR": ("sukkur", BARRAGE),
    "SUKKAR": ("sukkur", BARRAGE),
    "KOTRI": ("kotri", BARRAGE),
    "MANGLA": ("mangla", RESERVOIR),
    "RASUL": ("rasul", BARRAGE),
    "MARALA": ("marala", BARRAGE),
    "KHANKI": ("khanki", BARRAGE),
    "QADIRABA": ("qadirabad", BARRAGE),
    "TRIMMU": ("trimmu", BARRAGE),
    "PANJNAD": ("panjnad", BARRAGE),
    "PANJAND": ("panjnad", BARRAGE),
    "BALLOKI": ("balloki", BARRAGE),
    "BALOKI": ("balloki", BARRAGE),
    "SIDHNAI": ("sidhnai", BARRAGE),
    "SULEMANKI": ("sulemanki", BARRAGE),
    "ISLAM": ("islam", BARRAGE),
}
FIRST_CANAL = "C.J"  # link canals and Skardu temperature sit to the right of the last station, and are not read

VALUE_FIELDS = RESERVOIR
OUTPUT_COLUMNS = ["node_id", "observed_on", "printed_date", "reading_time", *VALUE_FIELDS, "source_file", "page"]

DATE_AT_LINE_START = re.compile(r"^\d{1,2}[-/] ?(?:\d{2}|[A-Za-z]{3})[-/ ]\d{2,4}\b", re.MULTILINE)
DATE_FORMATS = ["%d/%m/%Y", "%d-%b-%y", "%d-%m-%y"]
FLOW_VALUE = re.compile(r"\d{3,6}(\.\d+)?")
TIMES = {"0600", "600"}  # the only reading times printed
MIN_DAYS_ON_PAGE = 14  # the shortest table covers half a month
MIN_VALUES_IN_DAY_ROW = 3
MIN_STATIONS_IN_REPORT = 18  # 19 in most years; 2014 to 2017 have no Khanki
MIN_SHARE_OF_DATES_IN_ORDER = 0.8
MIN_SHARE_OF_DAYS_IN_COLUMN = 0.2  # some barrages have no downstream value on most days


def read_report(path: Path) -> pd.DataFrame:
    """Return one row per station per day from every daily flow page of the report."""
    rows = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            if is_daily_flow_page(page.extract_text()):
                table = max(page.extract_tables(), key=len)
                try:
                    page_rows = parse_table(table)
                except ValueError as error:
                    raise ValueError(f"{path.name}, page {page.page_number}: {error}") from error
                rows += [{**row, "source_file": path.name, "page": page.page_number} for row in page_rows]
            page.close()  # frees the page's memory; reports run to 200+ pages
    stations_found = {row["node_id"] for row in rows}
    if len(stations_found) < MIN_STATIONS_IN_REPORT:  # e.g. 2012 and 2013, where most pages have no dates
        raise ValueError(f"{path.name}: found only {len(stations_found)} stations: {sorted(stations_found)}")
    return pd.DataFrame(rows, columns=OUTPUT_COLUMNS)


def is_daily_flow_page(text: str) -> bool:
    text_upper = text.upper()
    has_flow_headings = "U/S" in text_upper or "INFLOW" in text_upper
    return (
        has_flow_headings
        and "PEAK" not in text_upper  # tables of yearly peaks also have a date on every line
        and len(DATE_AT_LINE_START.findall(text)) >= MIN_DAYS_ON_PAGE
    )


def parse_table(table: list[list[str | None]]) -> list[dict]:
    """Turn one page's table into rows. Raises ValueError if its shape isn't the expected one, instead of guessing."""
    lines = [[(cell or "").strip() for cell in line] for line in table]
    day_lines = [line for line in lines if sum(bool(FLOW_VALUE.fullmatch(cell)) for cell in line) >= MIN_VALUES_IN_DAY_ROW]
    heading_lines = [line for line in lines if line not in day_lines]
    # One printed column can span several table columns, so keep only those that hold values on enough days
    used_columns = [
        i for i in range(len(lines[0]))
        if sum(bool(line[i]) for line in day_lines) >= MIN_SHARE_OF_DAYS_IN_COLUMN * len(day_lines)
    ]
    time_column = next((i for i in used_columns if sum(line[i] in TIMES for line in day_lines) > len(day_lines) / 2), None)
    date_column = next(i for i in used_columns if i != time_column)
    value_columns = [i for i in used_columns if i not in (date_column, time_column)]

    stations = find_station_columns(heading_lines, value_columns)
    dates = assign_dates([line[date_column] for line in day_lines])

    rows = []
    for line, observed_on in zip(day_lines, dates):
        day = {
            "observed_on": observed_on,
            "printed_date": line[date_column],
            "reading_time": "" if time_column is None else line[time_column],
        }
        for node_id, fields, columns in stations:
            values = {field: read_cell(line, i, used_columns) for field, i in zip(fields, columns)}
            rows.append({"node_id": node_id, **day, **values})
    return rows


def read_cell(line: list[str], column: int, used_columns: list[int]) -> str:
    """The text in this column, or in the unused column beside it: on a few rows the cells sit one column off."""
    for i in (column, column - 1, column + 1):
        if i == column or (i < len(line) and i not in used_columns):
            if line[i]:
                return line[i]
    return ""


def find_station_columns(
    heading_lines: list[list[str]], value_columns: list[int]
) -> list[tuple[str, list[str], list[int]]]:
    """Give each station heading, from left to right, its columns: (node id, fields, table columns).

    Headings sit only roughly above their columns, so columns are handed out in order and the totals must match.
    """
    headings = find_headings(heading_lines)
    if not headings or headings[0][1] == FIRST_CANAL:
        raise ValueError("no known station in the headings")

    remaining = value_columns
    stations = []
    for (start, name), (next_start, next_name) in zip(headings, [*headings[1:], (None, None)]):
        node_id, fields = STATIONS[name]
        columns = remaining[: len(fields)]
        second_belongs_to_next = next_start is not None and len(columns) > 1 and columns[1] >= next_start
        last_has_one = next_start is None and len(columns) == 1 and abs(columns[0] - start) <= 1
        if fields == BARRAGE and (second_belongs_to_next or last_has_one):
            columns = columns[:1]  # no downstream values: Balloki and Sidhnai in 2018, Rasul in October 2018
        elif len(columns) < len(fields):
            raise ValueError(f"{node_id}: expected {len(fields)} columns, found {len(columns)}")
        stations.append((node_id, fields, columns))
        remaining = remaining[len(columns):]
        if next_name == FIRST_CANAL:
            if not remaining or abs(remaining[0] - next_start) > 1:
                raise ValueError("the station columns don't end where the link canals begin")
            return stations  # everything from here on is canals and temperature
    if remaining:
        raise ValueError(f"{len(remaining)} columns belong to no station")
    return stations


def find_headings(heading_lines: list[list[str]]) -> list[tuple[int, str]]:
    """Every station name in the headings, plus the first canal, as (table column, name) from left to right."""
    found = []
    for line in heading_lines:
        for column, cell in enumerate(line):
            text = re.sub(r"\s", "", cell).upper()
            names = [name for name in [*STATIONS, FIRST_CANAL] if name in text]
            found += [(column, text.index(name), name) for name in names]  # one cell can hold two names
    return [(column, name) for column, _, name in sorted(found)]


def assign_dates(printed: list[str]) -> list[dt.date]:
    """Number the rows as day 1, 2, 3… of the page's month, after checking that the printed dates agree.

    A few printed dates are missing or mistyped, e.g. "17-Aug 23" in a September table. The row order gives the day.
    """
    parsed = [parse_date(text) for text in printed]
    months = Counter((date.year, date.month) for date in parsed if date)
    if not months:
        raise ValueError("no readable dates")
    (year, month), _ = months.most_common(1)[0]
    dates = [dt.date(year, month, 1) + dt.timedelta(days=row) for row in range(len(printed))]
    in_order = sum(date == expected for date, expected in zip(parsed, dates))
    if dates[-1].month != month or in_order < MIN_SHARE_OF_DATES_IN_ORDER * len(dates):
        raise ValueError(f"the {len(dates)} rows are not consecutive days of {year}-{month:02d}")
    return dates


def parse_date(text: str) -> dt.date | None:
    text = re.sub(r"[-/ ]+", lambda match: "/" if "/" in match[0] else "-", text)
    for date_format in DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None
