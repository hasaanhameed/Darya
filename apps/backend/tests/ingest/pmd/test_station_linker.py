import numpy as np
import pandas as pd
import xarray as xr

from app.ingest.imerg.catchment_builder import trace_catchments
from app.ingest.pmd.station_linker import find_stations_near_edges, glofas_cell_centre, link_stations, review_stations

# A 4 x 4 piece of a 0.05° GloFAS grid, north row first. PCRaster LDD codes: 2 = flows south,
# 4 = west, 6 = east, 5 = outlet. Every cell drains into column 1, which flows south to the outlet.
# "up" sits on the river in row 1 and drains rows 0-1; "down" is the outlet and drains all 16 cells.
LDD = [
    [6, 2, 4, 4],
    [6, 2, 4, 4],
    [6, 2, 4, 4],
    [6, 5, 4, 4],
]
LATS = [34.175, 34.125, 34.075, 34.025]
LONS = [72.025, 72.075, 72.125, 72.175]
NODE_CELLS = pd.DataFrame([
    {"node_id": "up", "cell_lat": 34.125, "cell_lon": 72.075},
    {"node_id": "down", "cell_lat": 34.025, "cell_lon": 72.075},
])


def traced_cells() -> pd.DataFrame:
    ldd = xr.DataArray(np.array(LDD, dtype="float32"), coords={"lat": LATS, "lon": LONS}, dims=["lat", "lon"])
    return trace_catchments(ldd, NODE_CELLS)


def station(station_id, lat, lon, basin="indus") -> dict:
    """Shaped like a row of rain_stations.csv."""
    return {"id": station_id, "name": station_id.title(), "lat": lat, "lon": lon, "province": "GB", "basin": basin}


def links_of(links, station_id) -> set:
    rows = links[links["station_id"] == station_id]
    return set(zip(rows["node_id"], rows["area_type"]))


def local_cells(node_by_column: list[str]) -> pd.DataFrame:
    """A 5 x 5 block of local-area cells; each column belongs to the node given for it."""
    lats = [34.025, 34.075, 34.125, 34.175, 34.225]
    lons = [72.025, 72.075, 72.125, 72.175, 72.225]
    return pd.DataFrame(
        [{"node_id": node_by_column[col], "area_type": "local", "lat": lat, "lon": lon}
         for lat in lats for col, lon in enumerate(lons)]
    )


# --- cells ---

def test_finds_the_cell_containing_a_coordinate():
    assert glofas_cell_centre(pd.Series([34.07, 72.11])).tolist() == [34.075, 72.125]


def test_coordinate_on_a_cell_edge_goes_to_the_cell_north_or_east():
    assert glofas_cell_centre(pd.Series([34.05, 35.15])).tolist() == [34.075, 35.175]


# --- links ---

def test_upstream_station_links_to_its_node_and_every_node_below():
    links = link_stations(pd.DataFrame([station("gilgit", 34.17, 72.03)]), traced_cells())
    assert links_of(links, "gilgit") == {("up", "local"), ("up", "catchment"), ("down", "catchment")}


def test_station_below_the_upstream_node_links_only_to_the_node_below():
    links = link_stations(pd.DataFrame([station("plains", 34.03, 72.17)]), traced_cells())
    assert links_of(links, "plains") == {("down", "local"), ("down", "catchment")}


def test_station_outside_every_catchment_gets_no_links():
    links = link_stations(pd.DataFrame([station("karachi", 24.9, 67.1, basin="outside")]), traced_cells())
    assert links.empty


def test_station_without_coordinates_gets_no_links():
    links = link_stations(pd.DataFrame([station("unknown", None, None)]), traced_cells())
    assert links.empty


# --- review ---

def test_station_surrounded_by_one_local_area_is_not_near_an_edge():
    stations = pd.DataFrame([station("middle", 34.13, 72.08)])  # column 1; columns 0-2 are all "a"
    assert not find_stations_near_edges(stations, local_cells(["a", "a", "a", "b", "b"])).iloc[0]


def test_station_next_to_another_local_area_is_near_an_edge():
    stations = pd.DataFrame([station("border", 34.13, 72.13)])  # column 2; column 3 is "b"
    assert find_stations_near_edges(stations, local_cells(["a", "a", "a", "b", "b"])).iloc[0]


def test_review_lists_local_node_and_number_of_nodes_reached():
    stations = pd.DataFrame([station("gilgit", 34.17, 72.03), station("karachi", 24.9, 67.1, basin="outside")])
    cells = traced_cells()

    review = review_stations(stations, link_stations(stations, cells), cells).set_index("id")

    assert review.loc["gilgit", "local_node"] == "up"
    assert review.loc["gilgit", "catchment_nodes"] == 2
    assert pd.isna(review.loc["karachi", "local_node"])
    assert review.loc["karachi", "catchment_nodes"] == 0


def test_review_marks_basin_tags_that_disagree_with_the_link():
    stations = pd.DataFrame([
        station("tagged_indus_but_outside", 24.9, 67.1, basin="indus"),
        station("tagged_outside_but_inside", 34.17, 72.03, basin="outside"),
        station("agrees", 34.03, 72.17, basin="indus"),
    ])
    cells = traced_cells()

    review = review_stations(stations, link_stations(stations, cells), cells).set_index("id")

    assert review["basin_tag_disagrees"].to_dict() == {
        "tagged_indus_but_outside": True, "tagged_outside_but_inside": True, "agrees": False,
    }
