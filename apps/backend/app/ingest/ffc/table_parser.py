"""Read the "Major Rivers Flow Data" tables of an FFC Annual Flood Report (ADR-051, ADR-052).

Each page holds one month for a group of stations: a row per day, with the date, the reading time,
then each station's values from left to right. Values are returned as text, exactly as printed.
"""

import datetime as dt
import re
from pathlib import Path

import pandas as pd
import pdfplumber

RESERVOIR = ["level_ft", "inflow_cfs", "outflow_cfs"]
BARRAGE = ["inflow_cfs", "outflow_cfs"]
RIVER_GAUGE = ["inflow_cfs"]  # one flow value, with no upstream/downstream side

# The stations on each kind of page, left to right: (name printed in the heading, node id, its columns)
PAGE_LAYOUTS = [
    [("TARBELA", "tarbela", RESERVOIR), ("NOWSHERA", "nowshera", RIVER_GAUGE), ("KALABAGH", "jinnah", BARRAGE),
     ("CHASHMA", "chashma", RESERVOIR)],
    [("TAUNSA", "taunsa", BARRAGE), ("GUDDU", "guddu", BARRAGE), ("SUKKUR", "sukkur", BARRAGE),
     ("KOTRI", "kotri", BARRAGE)],
    [("MANGLA", "mangla", RESERVOIR), ("RASUL", "rasul", BARRAGE), ("MARALA", "marala", BARRAGE)],
    [("KHANKI", "khanki", BARRAGE), ("QADIRABAD", "qadirabad", BARRAGE), ("TRIMMU", "trimmu", BARRAGE),
     ("PANJNAD", "panjnad", BARRAGE)],
    [("BALLOKI", "balloki", BARRAGE), ("SIDHNAI", "sidhnai", BARRAGE), ("SULEMANKI", "sulemanki", BARRAGE),
     ("ISLAM", "islam", BARRAGE)],
]
VALUE_FIELDS = RESERVOIR
OUTPUT_COLUMNS = ["node_id", "observed_on", "reading_time", *VALUE_FIELDS, "source_file", "page"]
DATE_PATTERN = re.compile(r"\d{2}/\d{2}/\d{4}")


def read_report(path: Path) -> pd.DataFrame:
    """Return one row per station per day from every daily flow page of the report."""
    rows = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            if is_daily_flow_page(page.extract_text()):
                table = page.extract_tables()[0]
                rows += [{**row, "source_file": path.name, "page": page.page_number} for row in parse_table(table)]
            page.close()  # frees the page's memory; reports run to 200+ pages
    if not rows:
        raise ValueError(f"{path.name}: no daily flow tables found")
    return pd.DataFrame(rows, columns=OUTPUT_COLUMNS)


def is_daily_flow_page(text: str) -> bool:
    return "U/S" in text and "D/S" in text and len(DATE_PATTERN.findall(text)) >= 28  # a full month of dates


def parse_table(table: list[list[str | None]]) -> list[dict]:
    """Turn one page's table into rows. Raises ValueError if its shape isn't the expected one, instead of guessing."""
    # A merged cell comes back as its text followed by None. An empty cell is "", so dropping None keeps the columns.
    lines = [[cell.strip() for cell in line if cell is not None] for line in table]
    day_lines = [line for line in lines if line and DATE_PATTERN.fullmatch(line[0])]
    heading = " ".join(cell for line in lines if line not in day_lines for cell in line)
    stations = find_layout(heading)
    expected_cells = 2 + sum(len(fields) for _, _, fields in stations)

    rows = []
    for line in day_lines:
        if len(line) != expected_cells:
            raise ValueError(f"{line[0]}: expected {expected_cells} cells, found {len(line)}: {line}")
        observed_on = dt.datetime.strptime(line[0], "%d/%m/%Y").date()
        values = iter(line[2:])
        for _, node_id, fields in stations:
            readings = {field: next(values) for field in fields}
            rows.append({"node_id": node_id, "observed_on": observed_on, "reading_time": line[1], **readings})
    return rows


def find_layout(heading: str) -> list[tuple[str, str, list[str]]]:
    for stations in PAGE_LAYOUTS:
        if all(name in heading.upper() for name, _, _ in stations):
            return stations
    raise ValueError(f"unknown station heading: {heading!r}")
