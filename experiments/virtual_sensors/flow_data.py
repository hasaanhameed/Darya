"""Shared data for the river-flow virtual-gauge experiments (Track B).

Wide daily tables, one column per node:
- WAPDA inflow and outflow (cfs) at 6 stations, Jul 2022 - Oct 2026 (rows flagged `exclude` dropped)
- GloFAS v4 discharge at 21 nodes, converted to cfs here (the only unit conversion)
- IMERG catchment and local rainfall (mm/day) at 21 nodes
- ERA5 (Open-Meteo seamless) temperature and snow, averaged over each headwater catchment's points
"""

from pathlib import Path

import numpy as np
import pandas as pd

OBS_FILE = Path("C:/Darya/data/derived/forecast_dataset/observations_4950843294d9.csv")
ERA5_FILE = Path("C:/Darya/data/derived/openmeteo/era5seamless_daily.csv")
REPO = Path(__file__).resolve().parents[2]
EDGES_FILE = REPO / "apps/backend/app/ingest/hydrorivers/reach_edges.csv"
CELLS_FILE = REPO / "apps/backend/app/ingest/glofas/node_grid_cells.csv"

CFS_PER_M3S = 35.3147
WAPDA_STATIONS = ["tarbela", "ghazi_barotha", "jinnah", "chashma", "warsak", "mangla"]
HEADWATER_CATCHMENT = {"tarbela": "upper_indus", "ghazi_barotha": "upper_indus", "jinnah": "upper_indus",
                       "chashma": "upper_indus", "warsak": "kabul", "mangla": "jhelum"}
# Observed WAPDA outflows that feed each station from directly upstream (reach_edges.csv; Nowshera is not a WAPDA station).
WAPDA_UPSTREAM = {"tarbela": [], "ghazi_barotha": ["tarbela"], "jinnah": ["ghazi_barotha", "warsak"],
                  "chashma": ["jinnah"], "warsak": [], "mangla": []}


def m3s_to_cfs(values):
    return values * CFS_PER_M3S


def load_flow_tables() -> dict[str, pd.DataFrame]:
    obs = pd.read_csv(OBS_FILE, low_memory=False, usecols=["date", "node_id", "variable", "value", "source",
                                                           "quality_flag"])
    obs = obs[obs["quality_flag"] == "ok"]
    obs["date"] = pd.to_datetime(obs["date"])

    def wide(source, variable):
        part = obs[(obs["source"] == source) & (obs["variable"] == variable)]
        return part.pivot_table(index="date", columns="node_id", values="value")

    days = pd.date_range("2015-01-01", "2026-11-21", freq="D")
    tables = {
        "inflow_cfs": wide("wapda_hydel_synopsis", "inflow_cfs"),
        "outflow_cfs": wide("wapda_hydel_synopsis", "outflow_cfs"),
        "glofas_cfs": m3s_to_cfs(wide("glofas_v4_0", "discharge_m3s")),
        "catchment_rain_mm": wide("imerg_late", "catchment_rainfall_mm"),
        "local_rain_mm": wide("imerg_late", "local_rainfall_mm"),
    }
    era5 = pd.read_csv(ERA5_FILE, parse_dates=["date"])
    for column in ["temperature_c", "snow_depth_m", "snowfall_cm"]:
        tables[f"era5_{column}"] = era5.groupby(["date", "catchment"])[column].mean().unstack()
    return {name: table.reindex(days) for name, table in tables.items()}


def river_graph():
    edges = pd.read_csv(EDGES_FILE)
    cells = pd.read_csv(CELLS_FILE).set_index("node_id")
    return edges, cells


def year_of(index) -> np.ndarray:
    return np.asarray(index.year)
