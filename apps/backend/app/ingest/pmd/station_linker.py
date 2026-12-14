"""Link PMD rain stations to the nodes their rain drains to (ADR-049).

The catchment cells come from app.ingest.imerg.catchment_builder.trace_catchments: one row per
node, area type ("catchment" or "local") and 0.05° GloFAS cell centre.
"""

import numpy as np
import pandas as pd

GLOFAS_DEG = 0.05  # GloFAS cell size
NEIGHBOUR_OFFSETS = [-GLOFAS_DEG, 0, GLOFAS_DEG]  # the station's cell and the cells around it (about 5 km away)


def glofas_cell_centre(degrees: pd.Series) -> pd.Series:
    """Centre of the 0.05° GloFAS cell containing each coordinate, e.g. 34.07 -> 34.075.

    A coordinate exactly on a cell edge (e.g. 34.05) goes to the cell north or east of it.
    """
    cell_number = np.floor(np.round(degrees / GLOFAS_DEG, 6))  # round first, so 34.05 / 0.05 isn't 680.999...
    return np.round(cell_number * GLOFAS_DEG + GLOFAS_DEG / 2, 3)


def link_stations(stations: pd.DataFrame, catchment_cells: pd.DataFrame) -> pd.DataFrame:
    """One row per station, node and area type whose area contains the station's cell.

    `stations` is shaped like rain_stations.csv (id, lat, lon, ...). A station in no catchment,
    or without coordinates, gets no rows.
    """
    located = stations.dropna(subset=["lat", "lon"])
    station_cells = pd.DataFrame({
        "station_id": located["id"],
        "lat": glofas_cell_centre(located["lat"]),
        "lon": glofas_cell_centre(located["lon"]),
    })
    links = station_cells.merge(catchment_cells[["node_id", "area_type", "lat", "lon"]], on=["lat", "lon"])
    return links[["station_id", "node_id", "area_type"]].sort_values(["station_id", "area_type", "node_id"], ignore_index=True)


def find_stations_near_edges(stations: pd.DataFrame, catchment_cells: pd.DataFrame) -> pd.Series:
    """True for each station whose neighbouring cells drain to a different local node, or to none.

    Station coordinates are only accurate to about ±5 km (one cell), so these are the stations
    whose link could change once their coordinates are checked.
    """
    local_node_by_cell = catchment_cells[catchment_cells["area_type"] == "local"].set_index(["lat", "lon"])["node_id"]
    lat, lon = glofas_cell_centre(stations["lat"]), glofas_cell_centre(stations["lon"])

    neighbours = {}
    for lat_offset in NEIGHBOUR_OFFSETS:
        for lon_offset in NEIGHBOUR_OFFSETS:
            cells = pd.MultiIndex.from_arrays([np.round(lat + lat_offset, 3), np.round(lon + lon_offset, 3)])
            neighbours[(lat_offset, lon_offset)] = local_node_by_cell.reindex(cells).to_numpy()
    neighbours = pd.DataFrame(neighbours, index=stations.index)
    return neighbours.nunique(axis=1, dropna=False) > 1


def review_stations(stations: pd.DataFrame, links: pd.DataFrame, catchment_cells: pd.DataFrame) -> pd.DataFrame:
    """One row per station, to check the links by hand.

    - local_node: the first node its rain reaches (empty if it drains to none of our nodes);
    - catchment_nodes: how many nodes its rain reaches;
    - near_catchment_edge: a small coordinate error could change its link;
    - basin_tag_disagrees: the hand-made `basin` tag says "indus" but the station drains to no node,
      or says "outside" but it drains to one.
    """
    local_node = links[links["area_type"] == "local"].set_index("station_id")["node_id"]
    catchment_nodes = links[links["area_type"] == "catchment"].groupby("station_id").size()

    review = stations[["id", "name", "lat", "lon", "province", "basin"]].copy()
    review["local_node"] = review["id"].map(local_node)
    review["catchment_nodes"] = review["id"].map(catchment_nodes).fillna(0).astype(int)
    review["near_catchment_edge"] = find_stations_near_edges(stations, catchment_cells)
    review["basin_tag_disagrees"] = (review["basin"] == "indus") != (review["catchment_nodes"] > 0)
    return review
