"""Turn parsed FFC table rows into clean, flagged rows. Values are never corrected (ADR-052)."""

import pandas as pd

from app.ingest.ffc.daily_flow_parser import OUTPUT_COLUMNS, VALUE_FIELDS

NO_FLOW = "NIL"

NEIGHBOUR_WINDOW_DAYS = 7  # centred on the value being checked, as for WAPDA (ADR-017)
MIN_NEIGHBOURS_FOR_MEDIAN = 3
SUSPECT_LEVEL_JUMP_FT = 15
SUSPECT_FLOW_RATIO = 3
SUSPECT_FLOW_JUMP_CFS = 5000


def clean_flows(raw: pd.DataFrame) -> pd.DataFrame:
    """Convert the printed text to numbers and times, and flag problems.

    Flags: `not_numeric_<field>` (text that isn't a number, stored as empty), `duplicate_day` (the report
    prints this station and day twice, the first is kept) and `suspect_<field>` (far from the neighbouring days).
    """
    rows = raw.sort_values(["node_id", "observed_on"], kind="stable").reset_index(drop=True)
    checks = pd.DataFrame(index=rows.index)
    for name in VALUE_FIELDS:
        rows[name], checks[f"not_numeric_{name}"] = to_numbers(rows[name])
    rows["reading_time"] = pd.to_datetime(rows["reading_time"], format="%H%M", errors="coerce").dt.time

    key = ["node_id", "observed_on"]
    checks["duplicate_day"] = rows.duplicated(key, keep=False)
    first_of_day = ~rows.duplicated(key)
    rows, checks = rows[first_of_day], checks[first_of_day]

    for name in VALUE_FIELDS:
        checks[f"suspect_{name}"] = is_suspect(rows, name)

    flags = checks.apply(lambda row: [name for name in checks.columns if row[name]], axis=1, result_type="reduce")
    return rows[OUTPUT_COLUMNS].assign(flags=flags).reset_index(drop=True)


def to_numbers(cells: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (numbers, unreadable). "NIL" means no flow, so it is 0; an empty cell has no value."""
    text = cells.fillna("").astype(str).str.strip().str.replace(",", "")
    text = text.mask(text.str.upper() == NO_FLOW, "0")
    numbers = pd.to_numeric(text.where(text != ""), errors="coerce").astype(float)
    return numbers, (text != "") & numbers.isna()


def is_suspect(rows: pd.DataFrame, name: str) -> pd.Series:
    """True where a value is negative or far from the median of the same station's neighbouring days."""
    values = rows[name]
    median = rows.groupby("node_id")[name].transform(
        lambda station: station.rolling(NEIGHBOUR_WINDOW_DAYS, center=True, min_periods=MIN_NEIGHBOURS_FOR_MEDIAN).median()
    )
    jump = (values - median).abs()
    if name == "level_ft":
        return jump > SUSPECT_LEVEL_JUMP_FT
    out_of_proportion = (values > SUSPECT_FLOW_RATIO * median) | (values < median / SUSPECT_FLOW_RATIO)
    return (values < 0) | ((jump > SUSPECT_FLOW_JUMP_CFS) & out_of_proportion)
