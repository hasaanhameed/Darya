"""Builds the river graph and the per-season node tensors for the GNN bet.

Reuses the FFC benchmark loaders, so data and availability rules match exp/ffc-benchmark exactly.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

BENCHMARK = Path(__file__).resolve().parents[1] / "ffc_benchmark"
sys.path.insert(0, str(BENCHMARK))

from benchmark_data import (REFERENCE, SEASONS, load_edges, load_ffc_panel, load_glofas_cfs,  # noqa: E402
                            measured_nodes, release_column)

HISTORY_DAYS = 15  # 10 own lags + 5 days of delay for the oldest layer-1 day
MAX_LEAD = 5
STRUCTURES = ["dam", "barrage", "headworks", "gauge"]

MAIN_STEM = [("tarbela", "jinnah"), ("jinnah", "chashma"), ("chashma", "taunsa"),
             ("taunsa", "guddu"), ("guddu", "sukkur"), ("sukkur", "kotri")]


def measured_edges(nodes: list[str]) -> pd.DataFrame:
    """Edges between FFC nodes. An unmeasured node in between is skipped; one with no upstream is dropped."""
    edges = load_edges()
    out = []
    for row in edges.itertuples():
        up, down = row.upstream_node_id, row.downstream_node_id
        if down not in nodes:
            continue
        if up in nodes:
            out.append((up, down, row.prior_travel_days))
            continue
        for grand in edges[edges.downstream_node_id == up].itertuples():  # e.g. tarbela -> ghazi_barotha -> jinnah
            if grand.upstream_node_id in nodes:
                published = (grand.prior_travel_days or 0) + (row.prior_travel_days or 0)
                out.append((grand.upstream_node_id, down, published))
    return pd.DataFrame(out, columns=["upstream", "downstream", "published_days"])


def node_structure(nodes: list[str]) -> np.ndarray:
    types = pd.read_csv(REFERENCE / "node_types.csv").set_index("node_id")["structure"]
    return np.array([[float(types[n] == s) for s in STRUCTURES] for n in nodes], dtype=np.float32)


def topological_depth(nodes: list[str], edges: pd.DataFrame) -> int:
    depth = {n: 0 for n in nodes}
    for _ in nodes:
        for e in edges.itertuples():
            depth[e.downstream] = max(depth[e.downstream], depth[e.upstream] + 1)
    return max(depth.values())


class RiverData:
    """Raw log flows per season as arrays [days, nodes, channels]. Channels: inflow, release, (GloFAS)."""

    def __init__(self, with_glofas: bool = False):
        self.panel = load_ffc_panel()
        self.nodes = measured_nodes(self.panel)
        self.edges = measured_edges(self.nodes)
        self.with_glofas = with_glofas
        self.seasons = [s for s in SEASONS if not with_glofas or s >= 2015]
        columns = [[f"{n}_inflow", release_column(self.panel, n)] for n in self.nodes]
        glofas = load_glofas_cfs(self.panel) if with_glofas else None
        self.raw = {}
        for season in self.seasons:
            days = self.panel[self.panel.season == season]
            chans = [np.stack([days[c].to_numpy(dtype=float) for c, _ in columns], axis=1),
                     np.stack([days[c].to_numpy(dtype=float) for _, c in columns], axis=1)]
            if with_glofas:
                chans.append(np.stack([glofas.loc[days.index, n].to_numpy(dtype=float) for n in self.nodes], axis=1))
            self.raw[season] = np.log1p(np.clip(np.stack(chans, axis=2), 0, None))  # NaN stays NaN
        self.season_days = {s: self.panel.index[self.panel.season == s] for s in self.seasons}
        self.structure = node_structure(self.nodes)
        self.depth = topological_depth(self.nodes, self.edges)

    @property
    def channels(self) -> int:
        return 3 if self.with_glofas else 2

    def edge_index(self) -> tuple[np.ndarray, np.ndarray]:
        pos = {n: i for i, n in enumerate(self.nodes)}
        return (np.array([pos[u] for u in self.edges.upstream]), np.array([pos[d] for d in self.edges.downstream]))

    def stats(self, train_seasons):
        """Mean and spread per node and channel, and release terciles per node, from training seasons only."""
        stacked = np.concatenate([self.raw[s] for s in train_seasons], axis=0)
        mean, std = np.nanmean(stacked, axis=0), np.nanstd(stacked, axis=0) + 1e-6
        release = (stacked[:, :, 1] - mean[:, 1]) / std[:, 1]
        terciles = np.nanpercentile(release, [100 / 3, 200 / 3], axis=0).T  # [nodes, 2] in standardised units
        return mean, std, terciles

    def season_arrays(self, season, mean, std):
        """Padded, standardised arrays for one season.

        values: forward-filled inputs (0 where nothing known yet). observed: 1 where a real value exists.
        target: standardised value or NaN. Front pad HISTORY_DAYS, back pad MAX_LEAD.
        """
        z = (self.raw[season] - mean) / std
        observed = ~np.isnan(z)
        filled = pd.DataFrame(z.reshape(len(z), -1)).ffill().fillna(0.0).to_numpy().reshape(z.shape)
        pad_front = np.zeros((HISTORY_DAYS,) + z.shape[1:])
        pad_back = np.zeros((MAX_LEAD,) + z.shape[1:])
        values = np.concatenate([pad_front, filled, pad_back]).astype(np.float32)
        obs = np.concatenate([pad_front, observed, pad_back]).astype(np.float32)
        target = np.concatenate([pad_front * np.nan, z, pad_back * np.nan]).astype(np.float32)
        return values, obs, target
