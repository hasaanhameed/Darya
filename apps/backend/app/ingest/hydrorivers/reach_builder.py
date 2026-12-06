"""Build river reaches from HydroRIVERS: the river line between two nodes, widened into a strip (ADR-025)."""

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon
from shapely.ops import linemerge, substring

SNAP_RADIUS_KM = 5  # node coordinates are approximate to about ±0.05°
MAIN_RIVER_SHARE = 0.5  # segments draining at least half the largest area nearby are the main river
BUFFER_KM = 10  # strip width on each side of the river
MAX_SEGMENTS = 5000  # a trace this long has missed its end segment
WGS84 = "EPSG:4326"


def snap_nodes_to_rivers(
    rivers: gpd.GeoDataFrame,
    nodes: pd.DataFrame,
    manual_segments: dict[str, int] | None = None,
    radius_km: float = SNAP_RADIUS_KM,
) -> pd.DataFrame:
    """For each node (node_id, lat, lon), pick its HydroRIVERS segment: node_id, segment_id, upland_km2,
    distance_km, matched_by.

    Same rule as the GloFAS cell matcher: of the segments within `radius_km`, those draining at least
    half the largest upstream area nearby are on the main river (not a side stream), and the closest
    of those wins. `manual_segments` maps node_id -> HYRIV_ID for nodes a person checked by hand.
    """
    manual_segments = manual_segments or {}
    metric_crs = rivers.estimate_utm_crs()
    rivers_m = rivers.to_crs(metric_crs)
    points = gpd.GeoSeries(gpd.points_from_xy(nodes["lon"], nodes["lat"]), crs=WGS84).to_crs(metric_crs)

    matches = []
    for node_id, point in zip(nodes["node_id"], points):
        distance_km = rivers_m.distance(point) / 1000
        if node_id in manual_segments:
            chosen = rivers_m.index[rivers_m["HYRIV_ID"] == manual_segments[node_id]][0]
            matched_by = "manual"
        else:
            nearby = distance_km[distance_km <= radius_km]
            if nearby.empty:
                raise ValueError(f"node {node_id}: no river within {radius_km} km")
            upland = rivers_m.loc[nearby.index, "UPLAND_SKM"]
            chosen = nearby[upland >= MAIN_RIVER_SHARE * upland.max()].idxmin()
            matched_by = "search"
        matches.append({
            "node_id": node_id,
            "segment_id": int(rivers_m.at[chosen, "HYRIV_ID"]),
            "upland_km2": float(rivers_m.at[chosen, "UPLAND_SKM"]),
            "distance_km": round(float(distance_km[chosen]), 2),
            "matched_by": matched_by,
        })
    return pd.DataFrame(matches)


def trace_reach(rivers: pd.DataFrame, start_segment: int, end_segment: int) -> tuple[list[int], str]:
    """Follow the river downstream from `start_segment`; return the segment ids and how the reach ends.

    Ends at "node" on reaching `end_segment`, or at "confluence" where the river joins a bigger one:
    the stretch below belongs to the bigger river's reach, so no stretch is counted twice.
    """
    next_down = rivers.set_index("HYRIV_ID")["NEXT_DOWN"]
    upland = rivers.set_index("HYRIV_ID")["UPLAND_SKM"]
    biggest_inflow = rivers.groupby("NEXT_DOWN")["UPLAND_SKM"].max()

    path = [int(start_segment)]
    while path[-1] != end_segment:
        current = path[-1]
        following = int(next_down[current])
        if following == 0 or len(path) >= MAX_SEGMENTS:
            raise ValueError(f"segment {end_segment} is not downstream of segment {start_segment}")
        if upland[current] < biggest_inflow[following]:
            return path, "confluence"
        path.append(following)
    return path, "node"


def build_reaches(
    rivers: gpd.GeoDataFrame,
    nodes: pd.DataFrame,
    edges: pd.DataFrame,
    manual_segments: dict[str, int] | None = None,
    buffer_km: float = BUFFER_KM,
) -> gpd.GeoDataFrame:
    """One reach per edge (upstream_node_id, downstream_node_id, river).

    Columns: id, upstream_node_id, downstream_node_id, river, ends_at, length_km, strip_area_km2,
    buffer_km, centerline (MultiLineString) and strip (MultiPolygon), both in WGS84.
    The centerline runs from the upstream node to the downstream node (or the confluence). The strip
    is the centerline widened by `buffer_km` on each side, minus any part already taken by a bigger
    reach, so strips never overlap.
    """
    snapped = snap_nodes_to_rivers(rivers, nodes, manual_segments).set_index("node_id")
    node_points = dict(zip(nodes["node_id"], gpd.points_from_xy(nodes["lon"], nodes["lat"])))
    lines = rivers.set_index("HYRIV_ID").geometry
    upland = rivers.set_index("HYRIV_ID")["UPLAND_SKM"]

    rows = []
    for edge in edges.itertuples():
        up, down = edge.upstream_node_id, edge.downstream_node_id
        segments, ends_at = trace_reach(rivers, snapped.at[up, "segment_id"], snapped.at[down, "segment_id"])
        river_line = linemerge(list(lines[segments]))
        if not isinstance(river_line, LineString):
            raise ValueError(f"reach {up}_{down}: HydroRIVERS segments {segments} do not join into one line")
        start = river_line.project(node_points[up])
        end = river_line.project(node_points[down]) if ends_at == "node" else river_line.length
        rows.append({
            "id": f"{up}_{down}",
            "upstream_node_id": up,
            "downstream_node_id": down,
            "river": edge.river,
            "ends_at": ends_at,
            "end_upland_km2": upland[segments[-1]],
            "centerline": substring(river_line, start, end),
        })

    reaches = pd.DataFrame(rows)
    strips = _strips_without_overlap(reaches, buffer_km)
    utm_crs = [gpd.GeoSeries([line], crs=WGS84).estimate_utm_crs() for line in reaches["centerline"]]
    return gpd.GeoDataFrame(
        {
            "id": reaches["id"],
            "upstream_node_id": reaches["upstream_node_id"],
            "downstream_node_id": reaches["downstream_node_id"],
            "river": reaches["river"],
            "ends_at": reaches["ends_at"],
            "length_km": [_in_metres(line, crs).length / 1000 for line, crs in zip(reaches["centerline"], utm_crs)],
            "strip_area_km2": [_in_metres(strip, crs).area / 1e6 for strip, crs in zip(strips, utm_crs)],
            "buffer_km": float(buffer_km),
            "centerline": gpd.GeoSeries([_as_multi(line) for line in reaches["centerline"]], crs=WGS84),
            "strip": gpd.GeoSeries([_as_multi(strip) for strip in strips], crs=WGS84),
        },
        geometry="strip",
        crs=WGS84,
    )


def _strips_without_overlap(reaches: pd.DataFrame, buffer_km: float) -> list:
    """Widen each centerline (flat ends, so reaches meeting at a node don't overlap there).
    Bigger rivers go first and keep the junctions; each later strip loses what is already taken."""
    strips = {}
    taken = None
    for index in reaches.sort_values("end_upland_km2", ascending=False).index:
        line = reaches.at[index, "centerline"]
        utm = gpd.GeoSeries([line], crs=WGS84).estimate_utm_crs()
        strip = (
            gpd.GeoSeries([line], crs=WGS84).to_crs(utm).buffer(buffer_km * 1000, cap_style="flat")
            .to_crs(WGS84).iloc[0]
        )
        if taken is not None:
            strip = strip.difference(taken)
        taken = strip if taken is None else taken.union(strip)
        strips[index] = strip
    return [strips[index] for index in reaches.index]


def _in_metres(geometry, utm_crs):
    return gpd.GeoSeries([geometry], crs=WGS84).to_crs(utm_crs).iloc[0]


def _as_multi(geometry):
    if isinstance(geometry, LineString):
        return MultiLineString([geometry])
    if isinstance(geometry, Polygon):
        return MultiPolygon([geometry])
    return geometry
