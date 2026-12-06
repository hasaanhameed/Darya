import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString

from app.ingest.hydrorivers.reach_builder import build_reaches, snap_nodes_to_rivers, trace_reach

# A tiny river network near the equator (0.01° ≈ 1.1 km), shaped like HydroRIVERS:
#
#     20 (small side stream, flows south into 1)
#     |           10 (tributary, flows south into 3)
#     |           |
#   1 ---- 2 ---- 3 ---- 4 ---- (sea)       main river, flows east
RIVERS = gpd.GeoDataFrame(
    {
        "HYRIV_ID": [1, 2, 3, 4, 10, 20],
        "NEXT_DOWN": [2, 3, 4, 0, 3, 1],
        "UPLAND_SKM": [100.0, 110.0, 170.0, 180.0, 50.0, 1.0],
    },
    geometry=[
        LineString([(0.00, 0.0), (0.05, 0.0)]),
        LineString([(0.05, 0.0), (0.10, 0.0)]),
        LineString([(0.10, 0.0), (0.15, 0.0)]),
        LineString([(0.15, 0.0), (0.20, 0.0)]),
        LineString([(0.10, 0.10), (0.10, 0.0)]),
        LineString([(0.02, 0.02), (0.02, 0.0)]),
    ],
    crs="EPSG:4326",
)
NODES = pd.DataFrame({
    "node_id": ["upper", "lower", "side"],
    "lat": [0.002, 0.0, 0.07],
    "lon": [0.0205, 0.18, 0.101],
})
EDGES = pd.DataFrame({
    "upstream_node_id": ["upper", "side"],
    "downstream_node_id": ["lower", "lower"],
    "river": ["Main", "Side"],
})


def test_snaps_a_node_to_the_main_river_not_a_closer_side_stream():
    snapped = snap_nodes_to_rivers(RIVERS, NODES.iloc[[0]]).set_index("node_id")

    assert snapped.loc["upper", "segment_id"] == 1
    assert snapped.loc["upper", "matched_by"] == "search"


def test_snap_uses_a_manual_segment_when_given():
    snapped = snap_nodes_to_rivers(RIVERS, NODES.iloc[[0]], manual_segments={"upper": 2}).set_index("node_id")

    assert snapped.loc["upper", "segment_id"] == 2
    assert snapped.loc["upper", "matched_by"] == "manual"


def test_snap_fails_for_a_node_far_from_any_river():
    far_node = pd.DataFrame({"node_id": ["lost"], "lat": [1.0], "lon": [1.0]})

    with pytest.raises(ValueError, match="lost"):
        snap_nodes_to_rivers(RIVERS, far_node)


def test_traces_the_main_river_down_to_the_end_segment():
    assert trace_reach(RIVERS, 1, 4) == ([1, 2, 3, 4], "node")


def test_a_tributary_stops_where_it_joins_a_bigger_river():
    assert trace_reach(RIVERS, 10, 4) == ([10], "confluence")


def test_trace_fails_when_the_end_segment_is_never_reached():
    with pytest.raises(ValueError):
        trace_reach(RIVERS, 3, 1)  # 1 is upstream of 3


def test_builds_one_reach_per_edge_with_id_and_end_type():
    reaches = build_reaches(RIVERS, NODES, EDGES, buffer_km=1).set_index("id")

    assert list(reaches.index) == ["upper_lower", "side_lower"]
    assert reaches.loc["upper_lower", "ends_at"] == "node"
    assert reaches.loc["side_lower", "ends_at"] == "confluence"


def test_centerline_runs_from_node_to_node():
    reaches = build_reaches(RIVERS, NODES, EDGES, buffer_km=1).set_index("id")

    # upper sits at lon 0.0205 and lower at lon 0.18, both on the equator: 0.1595° ≈ 17.8 km
    assert reaches.loc["upper_lower", "length_km"] == pytest.approx(17.8, abs=0.2)
    # the tributary runs from the side node (lat 0.07) to the confluence (lat 0): ≈ 7.8 km
    assert reaches.loc["side_lower", "length_km"] == pytest.approx(7.8, abs=0.2)


def test_strips_do_not_overlap_and_the_main_river_keeps_the_junction():
    reaches = build_reaches(RIVERS, NODES, EDGES, buffer_km=1).set_index("id")
    main_strip, side_strip = reaches.loc["upper_lower", "strip"], reaches.loc["side_lower", "strip"]

    assert main_strip.intersection(side_strip).area == pytest.approx(0, abs=1e-12)
    # main strip ≈ 17.8 km long × 2 km wide (flat ends); trimming never touches the main river
    assert reaches.loc["upper_lower", "strip_area_km2"] == pytest.approx(17.8 * 2, rel=0.03)
    assert reaches.loc["side_lower", "strip_area_km2"] < 7.8 * 2


def test_geometries_are_multi_types_in_wgs84():
    reaches = build_reaches(RIVERS, NODES, EDGES, buffer_km=1)

    assert set(reaches["centerline"].geom_type) == {"MultiLineString"}
    assert set(reaches["strip"].geom_type) == {"MultiPolygon"}
    assert reaches.crs.to_epsg() == 4326
