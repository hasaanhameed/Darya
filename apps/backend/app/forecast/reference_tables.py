"""Read the reference tables in app/forecast/reference/ (copied from the experiments branch, unchanged)."""

from pathlib import Path

import pandas as pd

REFERENCE_DIR = Path(__file__).resolve().parent / "reference"


def read_river_edges() -> pd.DataFrame:
    """The river graph: upstream_node_id → downstream_node_id, with published travel times where known."""
    return pd.read_csv(REFERENCE_DIR / "river_edges.csv")


def read_flood_limits() -> pd.DataFrame:
    """FFC flood limits per node in cfs (low_cfs ... exceptional_cfs), indexed by node_id."""
    return pd.read_csv(REFERENCE_DIR / "ffc_flood_thresholds.csv").set_index("node_id")


def read_node_types() -> pd.Series:
    """Structure per node: dam, barrage, headworks or gauge."""
    return pd.read_csv(REFERENCE_DIR / "node_types.csv").set_index("node_id")["structure"]
