"""Turn parsed FFC daily flow rows into clean, flagged rows. Values are never corrected (ADR-052)."""

import itertools

import pandas as pd

from app.ingest.ffc.daily_flow_parser import VALUE_FIELDS, parse_date

FLOW_FIELDS = ["inflow_cfs", "outflow_cfs"]
NO_FLOW = "NIL"
NO_READING = ["-", "NR", "NOT RECEIVED"]

NEIGHBOUR_WINDOW_DAYS = 7  # centred on the value being checked, as for WAPDA (ADR-017)
MIN_NEIGHBOURS_FOR_MEDIAN = 3
SUSPECT_LEVEL_JUMP_FT = 15
SUSPECT_FLOW_RATIO = 3
SUSPECT_FLOW_JUMP_CFS = 5000
FLOOD_MATCH_SHARE = 0.2  # inflow and outflow within 20% of each other
COPIED_MIN_DAYS = 10
COPIED_MIN_SHARE = 0.8

OUTPUT_COLUMNS = ["node_id", "observed_on", "reading_time", *VALUE_FIELDS, "flags", "source_file", "page"]


def clean_flows(raw: pd.DataFrame) -> pd.DataFrame:
    """Convert the printed text to numbers and times, keep one row per station and day, and flag problems.

    Flags (meanings in docs/DATA.md): `date_from_row_order`, `duplicate_day`, and per value column
    `not_numeric_<field>`, `copied_<field>` and `suspect_<field>`.
    """
    # a page printed twice with the same values is not a conflict
    rows = raw.drop_duplicates(["node_id", "observed_on", *VALUE_FIELDS])
    rows = rows.sort_values(["node_id", "observed_on"], kind="stable").reset_index(drop=True)

    checks = pd.DataFrame(index=rows.index)
    checks["date_from_row_order"] = rows["printed_date"].map(parse_date) != rows["observed_on"]
    for name in VALUE_FIELDS:
        rows[name], checks[f"not_numeric_{name}"] = to_numbers(rows[name])
    rows["reading_time"] = pd.to_datetime(rows["reading_time"].str.zfill(4), format="%H%M", errors="coerce").dt.time

    key = ["node_id", "observed_on"]
    checks["duplicate_day"] = rows.duplicated(key, keep=False)
    first_of_day = ~rows.duplicated(key)
    rows, checks = rows[first_of_day], checks[first_of_day].copy()

    copied = find_copied_values(rows)
    for name in FLOW_FIELDS:
        checks[f"copied_{name}"] = copied[name]
    for name in VALUE_FIELDS:
        checks[f"suspect_{name}"] = is_suspect(rows, name)

    flags = checks.apply(lambda row: [name for name in checks.columns if row[name]], axis=1, result_type="reduce")
    return rows.assign(flags=flags)[OUTPUT_COLUMNS].reset_index(drop=True)


def to_numbers(cells: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (numbers, unreadable). "NIL" means no flow, so it is 0; "-", "NR" and empty cells have no value."""
    text = cells.fillna("").astype(str).str.strip().str.upper().str.replace(",", "")
    text = text.mask(text == NO_FLOW, "0").mask(text.isin(NO_READING), "")
    numbers = pd.to_numeric(text.where(text != ""), errors="coerce").astype(float)
    return numbers, (text != "") & numbers.isna()


def find_copied_values(rows: pd.DataFrame) -> pd.DataFrame:
    """True where a whole month of a station's flow column repeats another station's column on the same page.

    The 2022 report prints Khanki's inflow again as Panjnad's outflow. Both columns are flagged,
    because the numbers alone don't show which one is the copy.
    """
    copied = pd.DataFrame(False, index=rows.index, columns=FLOW_FIELDS)
    for _, page_rows in rows.groupby(["source_file", "page"]):
        by_day = page_rows.pivot(index="observed_on", columns="node_id", values=FLOW_FIELDS)
        for (field, node), (other_field, other_node) in itertools.combinations(by_day.columns, 2):
            if node == other_node:
                continue  # a barrage passing all its water on has equal inflow and outflow
            values, others = by_day[(field, node)], by_day[(other_field, other_node)]
            has_flow = (values > 0) & (others > 0)
            same_days = (values == others)[has_flow]
            if len(same_days) >= COPIED_MIN_DAYS and same_days.mean() >= COPIED_MIN_SHARE:
                copied.loc[page_rows.index[page_rows["node_id"] == node], field] = True
                copied.loc[page_rows.index[page_rows["node_id"] == other_node], other_field] = True
    return copied


def is_suspect(rows: pd.DataFrame, name: str) -> pd.Series:
    """True where a value is negative or far from the median of the same station's neighbouring days.

    A sudden high flow is not suspect when the station's other flow column shows it too: that is a real
    flood wave, such as Marala and Qadirabad in September 2014, not a typo in one number.
    """
    values = rows[name]
    median = rows.groupby("node_id")[name].transform(
        lambda station: station.rolling(NEIGHBOUR_WINDOW_DAYS, center=True, min_periods=MIN_NEIGHBOURS_FOR_MEDIAN).median()
    )
    jump = (values - median).abs()
    if name == "level_ft":
        return jump > SUSPECT_LEVEL_JUMP_FT
    other = rows["outflow_cfs" if name == "inflow_cfs" else "inflow_cfs"]
    seen_in_both = (values - other).abs() <= FLOOD_MATCH_SHARE * values
    too_high = (values > SUSPECT_FLOW_RATIO * median) & ~seen_in_both
    too_low = values < median / SUSPECT_FLOW_RATIO
    return (values < 0) | ((jump > SUSPECT_FLOW_JUMP_CFS) & (too_high | too_low))
