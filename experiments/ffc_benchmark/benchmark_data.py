"""Loads the FFC flood-season panel, the river graph, FFC thresholds, GloFAS and Sentinel-1 for the benchmark.

Every series is one value per node per day, July to October. Flows are in cusecs (cfs).
"""

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
REFERENCE = REPO / "apps/backend/app/forecast/reference"
FFC_FILE = Path("C:/Darya/data/derived/virtual_sensors/ffc_daily_flows_clean.csv")
CACHE_DIR = Path("C:/Darya/data/derived/ffc_benchmark")
SEASONS = [2014, 2015, 2016, 2017, 2018, 2020, 2021, 2022, 2023]
CFS_PER_M3S = 35.3147


def load_ffc_panel() -> pd.DataFrame:
    """Wide table: one row per day (Jul-Oct of each season), columns '<node>_inflow', '<node>_outflow', '<node>_level'."""
    rows = pd.read_csv(FFC_FILE, parse_dates=["observed_on"])
    wide = rows.pivot_table(index="observed_on", columns="node_id",
                            values=["inflow_cfs", "outflow_cfs", "level_ft"], aggfunc="first")
    wide.columns = [f"{node}_{field.split('_')[0]}" for field, node in wide.columns]
    days = pd.DatetimeIndex([d for season in SEASONS
                             for d in pd.date_range(f"{season}-07-01", f"{season}-10-31")])
    panel = wide.reindex(days)
    panel.index.name = "day"
    panel["season"] = panel.index.year
    return panel


def load_edges() -> pd.DataFrame:
    return pd.read_csv(REFERENCE / "river_edges.csv")


def load_thresholds() -> pd.Series:
    """FFC 'Low' flood threshold (cfs) per node."""
    table = pd.read_csv(REFERENCE / "ffc_flood_thresholds.csv")
    return table.set_index("node_id")["low_cfs"]


def measured_nodes(panel: pd.DataFrame) -> list[str]:
    return sorted({c.rsplit("_", 1)[0] for c in panel.columns if c.endswith("_inflow")})


def upstream_nodes(node: str, edges: pd.DataFrame, available: list[str], hops: int = 1) -> list[str]:
    """Measured nodes up to `hops` steps upstream. An unmeasured node (Ghazi Barotha, Warsak) is passed through."""
    found, frontier = [], [node]
    for _ in range(hops):
        parents = edges[edges.downstream_node_id.isin(frontier)].upstream_node_id.tolist()
        next_frontier = []
        for p in parents:
            if p in available:
                found.append(p)
                next_frontier.append(p)
            else:  # skip through a node without FFC data
                grand = edges[edges.downstream_node_id == p].upstream_node_id.tolist()
                found += [g for g in grand if g in available]
                next_frontier += grand
        frontier = next_frontier
    return list(dict.fromkeys(found))


def release_column(panel: pd.DataFrame, node: str) -> str:
    """The flow a node passes downstream: outflow when FFC gives it, else inflow."""
    col = f"{node}_outflow"
    return col if col in panel and panel[col].notna().mean() > 0.5 else f"{node}_inflow"


def load_glofas_cfs(panel: pd.DataFrame) -> pd.DataFrame:
    """GloFAS discharge per node in cfs, on the panel's days (empty before 2015)."""
    g = pd.read_csv(CACHE_DIR / "glofas_flood_seasons.csv", parse_dates=["observed_on"])
    wide = g.pivot_table(index="observed_on", columns="node_id", values="discharge_m3s") * CFS_PER_M3S
    return wide.reindex(panel.index)


def load_sentinel1() -> pd.DataFrame:
    w = pd.read_csv(CACHE_DIR / "sentinel1_reach_water.csv", parse_dates=["acquired_at"])
    w["day"] = (w.acquired_at.dt.tz_convert("Asia/Karachi").dt.tz_localize(None).dt.normalize())
    return w


def log_flow(values: pd.Series) -> pd.Series:
    return np.log1p(values.clip(lower=0))
