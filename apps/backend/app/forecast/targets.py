"""What is forecast, and which nodes sit upstream of what (plan 2.3, ADR-032).

A target series is one node's variable, scored at leads 1, 2 and 3. Ghazi Barotha is not scored
(ADR-032), but it is a predictor for Jinnah and Chashma.
"""

from dataclasses import dataclass

import pandas as pd

from app.forecast.reference_tables import read_river_edges


@dataclass(frozen=True)
class Target:
    key: str          # e.g. "jinnah_outflow"
    node_id: str
    variable: str     # outflow_cfs or inflow_cfs
    group: str        # headwater, boundary_inflow or main_stem (reported separately)


TARGETS = [
    Target("tarbela_outflow", "tarbela", "outflow_cfs", "headwater"),
    Target("warsak_outflow", "warsak", "outflow_cfs", "headwater"),
    Target("mangla_outflow", "mangla", "outflow_cfs", "headwater"),
    Target("tarbela_inflow", "tarbela", "inflow_cfs", "boundary_inflow"),
    Target("mangla_inflow", "mangla", "inflow_cfs", "boundary_inflow"),
    Target("jinnah_outflow", "jinnah", "outflow_cfs", "main_stem"),
    Target("chashma_outflow", "chashma", "outflow_cfs", "main_stem"),
]
MEASURED_NODES = ["tarbela", "ghazi_barotha", "warsak", "jinnah", "chashma", "mangla"]
TARGET_BY_KEY = {target.key: target for target in TARGETS}


def ancestors(node_id: str, edges: pd.DataFrame | None = None) -> list[str]:
    """Every node upstream of `node_id`, nearest first (breadth-first along the edges)."""
    edges = read_river_edges() if edges is None else edges
    parents = edges.groupby("downstream_node_id")["upstream_node_id"].apply(list).to_dict()
    found, frontier = [], [node_id]
    while frontier:
        next_frontier = []
        for node in frontier:
            for parent in parents.get(node, []):
                if parent not in found:
                    found.append(parent)
                    next_frontier.append(parent)
        frontier = next_frontier
    return found


def measured_ancestors(node_id: str, measured_nodes: list[str] = MEASURED_NODES) -> list[str]:
    """Upstream nodes with measured flow. The default is the 6 WAPDA nodes; the FFC runs (R5F) pass their 19."""
    return [node for node in ancestors(node_id) if node in measured_nodes]
