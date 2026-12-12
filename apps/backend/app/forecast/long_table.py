"""Turn the per-source tables into one long table: one row per day, node and variable (plan E0, step 1).

Columns: date, node_id, variable, value, unit, source, available_at, ingested_at, quality_flag, flags.
- `date` is the day the value covers (a date, as stored in each source table).
- `available_at` is when the value became known, from the data-availability table (ADR-031).
  `ingested_at` is not used for this, because every row was loaded in late 2026.
- `quality_flag` is "exclude" when one of the source's exclude flags (docs/DATA.md) applies to
  this variable, otherwise "ok". Values are never changed.
"""

import pandas as pd

COLUMNS = [
    "date", "node_id", "variable", "value", "unit", "source",
    "available_at", "ingested_at", "quality_flag", "flags",
]

UNITS = {"cfs": "cfs", "ft": "ft", "m3s": "m3/s", "mm": "mm", "km2": "km2", "fraction": "fraction"}

WAPDA_SOURCE = "wapda_hydel_synopsis"
GLOFAS_SOURCE = "glofas_v4_0"
IMERG_SOURCE = "imerg_late"
SENTINEL1_SOURCE = "sentinel1_edge_otsu_v1"
SENTINEL1_EXCLUDE_FLAGS = {"no_valid_pixels"}
SENTINEL1_VARIABLES = {"flood_area_km2": "flood_area_km2", "water_area_km2": "water_area_km2",
                       "covered_fraction": "covered_fraction"}

# WAPDA database column -> variable name in the long table (total outflow is the outflow to trust)
WAPDA_VARIABLES = {"level_ft": "level_ft", "inflow_cfs": "inflow_cfs", "outflow_total_cfs": "outflow_cfs"}
GLOFAS_EXCLUDE_FLAGS = {"missing_value", "negative_value"}
IMERG_EXCLUDE_FLAGS = {"low_coverage", "missing_value"}


def unit_of(variable: str) -> str:
    """The unit is the last part of the variable name, e.g. outflow_cfs -> cfs."""
    return UNITS[variable.rsplit("_", 1)[1]]


def wapda_exclude_flags(column: str) -> set[str]:
    """WAPDA flags that mean "exclude" for one value column (docs/DATA.md, WAPDA flags)."""
    return {f"suspect_{column}", f"not_numeric_{column}", "repeated_previous_day"}


def melt_source(rows: pd.DataFrame, value_columns: dict[str, str], source: str,
                exclude_flags_by_column: dict[str, set[str]]) -> pd.DataFrame:
    """One row per day, node and variable from a wide source table. Rows without a value are dropped."""
    parts = []
    for column, variable in value_columns.items():
        exclude_flags = exclude_flags_by_column[column]
        part = pd.DataFrame({
            "date": pd.to_datetime(rows["observed_on"]),
            "node_id": rows["node_id"],
            "variable": variable,
            "value": rows[column].astype(float),
            "unit": unit_of(variable),
            "source": source,
            "ingested_at": rows["ingested_at"],
            "quality_flag": rows["flags"].map(lambda flags: "exclude" if exclude_flags & set(flags) else "ok"),
            "flags": rows["flags"].map(";".join),
        })
        parts.append(part)
    long = pd.concat(parts, ignore_index=True)
    return long[long["value"].notna()]


def wapda_to_long(rows: pd.DataFrame) -> pd.DataFrame:
    return melt_source(rows, WAPDA_VARIABLES, WAPDA_SOURCE,
                       {column: wapda_exclude_flags(column) for column in WAPDA_VARIABLES})


def glofas_to_long(rows: pd.DataFrame) -> pd.DataFrame:
    return melt_source(rows, {"discharge_m3s": "discharge_m3s"}, GLOFAS_SOURCE,
                       {"discharge_m3s": GLOFAS_EXCLUDE_FLAGS})


def imerg_to_long(rows: pd.DataFrame) -> pd.DataFrame:
    columns = {"catchment_rainfall_mm": "catchment_rainfall_mm", "local_rainfall_mm": "local_rainfall_mm"}
    return melt_source(rows, columns, IMERG_SOURCE, {column: IMERG_EXCLUDE_FLAGS for column in columns})


def sentinel1_to_long(passes: pd.DataFrame) -> pd.DataFrame:
    """Sentinel-1 water per reach and day. `node_id` holds the reach id (e.g. "chashma_taunsa").

    A reach can have more than one pass on a day (different orbits). The pass that saw the most of the
    strip is kept, so there is one value per date, reach and variable.
    """
    best = passes.assign(observed_on=passes["acquired_at"].dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize())
    best = best.sort_values("covered_fraction", ascending=False).drop_duplicates(["reach_id", "observed_on"])
    best = best.rename(columns={"reach_id": "node_id"})
    return melt_source(best, SENTINEL1_VARIABLES, SENTINEL1_SOURCE,
                       {column: SENTINEL1_EXCLUDE_FLAGS for column in SENTINEL1_VARIABLES})


def add_available_at(long: pd.DataFrame, availability: pd.DataFrame) -> pd.DataFrame:
    """Set available_at = 00:00 UTC of the day + the source's delay. Every (source, variable) must have one."""
    delays = availability.set_index(["source", "variable"])["available_after_hours"]
    keys = pd.MultiIndex.from_frame(long[["source", "variable"]])
    missing = keys.difference(delays.index)
    if len(missing):
        raise ValueError(f"No availability entry for {list(missing)}")
    hours = delays.reindex(keys).to_numpy()
    available_at = long["date"].dt.tz_localize("UTC") + pd.to_timedelta(hours, unit="h")
    return long.assign(available_at=available_at.to_numpy())


def build_long_table(wapda: pd.DataFrame, glofas: pd.DataFrame, imerg: pd.DataFrame,
                     availability: pd.DataFrame, sentinel1: pd.DataFrame | None = None) -> pd.DataFrame:
    """The full long table, sorted so the same inputs always give the same file."""
    parts = [wapda_to_long(wapda), glofas_to_long(glofas), imerg_to_long(imerg)]
    if sentinel1 is not None:
        parts.append(sentinel1_to_long(sentinel1))
    long = pd.concat(parts, ignore_index=True)
    long = add_available_at(long, availability)
    if long.duplicated(["date", "node_id", "variable"]).any():
        raise ValueError("More than one value for the same date, node and variable")
    return long[COLUMNS].sort_values(["source", "node_id", "variable", "date"], ignore_index=True)
