"""The river network as the dashboard draws it: nodes with their FFC flood limits, and reaches with their course."""

import json
import math

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.forecast.reference_tables import read_flood_limits, read_node_types
from app.models import Node, Reach
from app.risk.categories import LIMIT_COLUMNS

PATH_SIMPLIFY_DEGREES = 0.005  # about 500 m, plenty for the map
STRUCTURE_SUFFIXES = (" Dam", " Barrage", " Headworks")
FLOW_NOTES = {
    "ghazi_barotha": "WAPDA reports the power channel only, not the whole river. FFC has no daily flows here.",
    "warsak": "Only WAPDA reports this dam; FFC has no daily flows here, so there is no forecast.",
}


def short_name(name: str) -> str:
    """"Sukkur Barrage" → "Sukkur"."""
    for suffix in STRUCTURE_SUFFIXES:
        name = name.removesuffix(suffix)
    return name


def flood_limits_kcfs(node_id: str, limits) -> dict | None:
    """The node's FFC limits in thousands of cusecs, as the dashboard's FloodLimits, or None when it has none."""
    if node_id not in limits.index:
        return None
    row = limits.loc[node_id]
    values = [None if math.isnan(row[c]) else row[c] / 1000 for c in LIMIT_COLUMNS]
    keys = ["low_kcfs", "medium_kcfs", "high_kcfs", "very_high_kcfs", "exceptional_kcfs"]
    return dict(zip(keys, values))


async def read_network(session: AsyncSession) -> dict:
    limits, structures = read_flood_limits(), read_node_types().set_index("node_id")["structure"]
    nodes = (await session.execute(select(Node).order_by(Node.id))).scalars().all()
    path_json = func.ST_AsGeoJSON(func.ST_GeometryN(func.ST_Simplify(Reach.centerline, PATH_SIMPLIFY_DEGREES), 1))
    reaches = (await session.execute(
        select(Reach.id, Reach.river, Reach.upstream_node_id, Reach.downstream_node_id, path_json))).all()
    return {
        "nodes": [{
            "id": node.id,
            "name": short_name(node.name),
            "river": node.river,
            "type": structures.get(node.id, "gauge"),
            "lat": node.lat,
            "lon": node.lon,
            "flood_limits": flood_limits_kcfs(node.id, limits),
            "flow_note": FLOW_NOTES.get(node.id),
        } for node in nodes],
        "reaches": [{
            "id": reach_id,
            "river": river,
            "from_node_id": upstream,
            "to_node_id": downstream,
            "path": json.loads(path)["coordinates"],
        } for reach_id, river, upstream, downstream, path in reaches],
    }
