"""Data for the FFC rerun of the river-flow virtual gauges (Track B on the FFC nodes).

FFC daily flows (main, 2026-12-15) give measured flow at 19 nodes; WAPDA gives 6. These are wide daily tables,
one column per node, on FFC's own dates (ADR-052; at the WAPDA dams FFC's date is one day after WAPDA's).
Only flood seasons with GloFAS inputs are used: Jul-Oct 2015-2018 and 2020-2023 (2014 has no GloFAS; 2019 is not loaded).

GloFAS, IMERG and ERA5 come from the same files as flow_data.py, so only the measured flow is new.
"""

from pathlib import Path

import pandas as pd

from flow_data import load_flow_tables, river_graph

FFC_FILE = Path("C:/Darya/data/derived/virtual_sensors/ffc_daily_flows_clean.csv")
SEASONS = [2015, 2016, 2017, 2018, 2020, 2021, 2022, 2023]

# The ERA5 headwater catchment each node drains from (only three are available). The Chenab, Ravi and Sutlej
# nodes above their junctions with the Jhelum or the Indus have none, so their weather inputs stay empty.
HEADWATER_CATCHMENT = {
    "tarbela": "upper_indus", "jinnah": "upper_indus", "chashma": "upper_indus", "taunsa": "upper_indus",
    "guddu": "upper_indus", "sukkur": "upper_indus", "kotri": "upper_indus",
    "nowshera": "kabul", "mangla": "jhelum", "rasul": "jhelum", "trimmu": "jhelum", "panjnad": "jhelum",
}


def load_ffc_tables() -> dict[str, pd.DataFrame]:
    """FFC inflow, outflow (cfs) and level (ft), plus the GloFAS/IMERG/ERA5 tables of flow_data, on one daily index."""
    tables = load_flow_tables()
    ffc = pd.read_csv(FFC_FILE, parse_dates=["observed_on"])
    for variable in ["inflow_cfs", "outflow_cfs", "level_ft"]:
        tables[f"ffc_{variable}"] = ffc.pivot(index="observed_on", columns="node_id", values=variable)
    days = pd.date_range("2015-01-01", "2023-12-31", freq="D")
    tables = {name: table.reindex(days) for name, table in tables.items()}
    # Nowshera is a river gauge with one value (stored as inflow); it is also the flow that passes downstream.
    tables["ffc_passing_cfs"] = tables["ffc_outflow_cfs"].copy()
    tables["ffc_passing_cfs"]["nowshera"] = tables["ffc_inflow_cfs"]["nowshera"]
    return tables


def ffc_nodes(tables: dict[str, pd.DataFrame]) -> list[str]:
    return sorted(tables["ffc_inflow_cfs"].columns)


def in_season(index: pd.DatetimeIndex) -> pd.Series:
    return pd.Series(index.month.isin([7, 8, 9, 10]) & index.year.isin(SEASONS), index=index)


def nearest_measured_upstream(node: str, measured: set[str], edges: pd.DataFrame) -> list[str]:
    """The first measured node on each branch above `node` (e.g. Jinnah -> Tarbela, via unmeasured Ghazi Barotha, and Nowshera)."""
    found = []
    for parent in edges.loc[edges["downstream_node_id"] == node, "upstream_node_id"]:
        found += [parent] if parent in measured else nearest_measured_upstream(parent, measured, edges)
    return found


def nearest_measured_downstream(node: str, measured: set[str], edges: pd.DataFrame) -> str | None:
    children = edges.loc[edges["upstream_node_id"] == node, "downstream_node_id"].tolist()
    if not children:
        return None
    return children[0] if children[0] in measured else nearest_measured_downstream(children[0], measured, edges)


def measured_neighbours(nodes: list[str]) -> tuple[dict[str, list[str]], dict[str, str | None], pd.Series]:
    """Nearest measured nodes upstream and downstream of each node, and each node's GloFAS upstream area (km2)."""
    edges, cells = river_graph()
    measured = set(nodes)
    ups = {node: nearest_measured_upstream(node, measured, edges) for node in nodes}
    downs = {node: nearest_measured_downstream(node, measured, edges) for node in nodes}
    return ups, downs, cells["upstream_area_km2"]
