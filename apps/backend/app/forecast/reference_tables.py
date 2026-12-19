"""Read the committed reference tables in app/forecast/reference/ (ADR-030)."""

from pathlib import Path

import pandas as pd

REFERENCE_DIR = Path(__file__).resolve().parent / "reference"


def read_data_availability() -> pd.DataFrame:
    """When each source's value for a day becomes known: hours after 00:00 UTC of that day (ADR-031)."""
    return pd.read_csv(REFERENCE_DIR / "data_availability.csv")


def read_ffc_thresholds() -> pd.DataFrame:
    """FFC flood-category thresholds, design capacity and historic peak per node, in cusecs."""
    return pd.read_csv(REFERENCE_DIR / "ffc_flood_thresholds.csv", parse_dates=["historic_peak_on"])


def read_flood_limits() -> pd.DataFrame:
    """FFC flood limits per node in cfs (low_cfs ... exceptional_cfs), indexed by node_id."""
    return pd.read_csv(REFERENCE_DIR / "ffc_flood_thresholds.csv").set_index("node_id")


def read_node_types() -> pd.DataFrame:
    """Each node's structure (dam, barrage, ...) and the group its scores are reported in."""
    return pd.read_csv(REFERENCE_DIR / "node_types.csv")


def read_river_edges() -> pd.DataFrame:
    """Directed river edges, upstream to downstream, with the published travel time where one exists."""
    return pd.read_csv(REFERENCE_DIR / "river_edges.csv")
