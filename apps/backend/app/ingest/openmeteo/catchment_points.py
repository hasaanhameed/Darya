"""The 16 fixed points whose weather describes each catchment (ADR-047).

Points are chosen by hand to cover snow and glacier zones (upper Indus), the Hindu Kush and Kabul valley (Kabul)
and the Pir Panjal and Poonch hills (Jhelum). Coordinates are rounded; Open-Meteo snaps each to its own grid.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class WeatherPoint:
    key: str
    catchment: str       # upper_indus, kabul or jhelum
    latitude: float
    longitude: float


POINTS = [
    WeatherPoint("skardu", "upper_indus", 35.30, 75.63),
    WeatherPoint("gilgit", "upper_indus", 35.92, 74.31),
    WeatherPoint("hunza", "upper_indus", 36.32, 74.90),
    WeatherPoint("baltoro", "upper_indus", 35.75, 76.35),
    WeatherPoint("deosai", "upper_indus", 34.98, 75.50),
    WeatherPoint("astore", "upper_indus", 35.34, 74.86),
    WeatherPoint("chitral", "kabul", 35.85, 71.79),
    WeatherPoint("kalam", "kabul", 35.49, 72.58),
    WeatherPoint("kabul_city", "kabul", 34.53, 69.17),
    WeatherPoint("peshawar", "kabul", 34.01, 71.58),
    WeatherPoint("srinagar", "jhelum", 34.08, 74.80),
    WeatherPoint("gulmarg", "jhelum", 34.05, 74.38),
    WeatherPoint("neelum", "jhelum", 34.60, 74.00),
    WeatherPoint("muzaffarabad", "jhelum", 34.37, 73.47),
    WeatherPoint("murree", "jhelum", 33.91, 73.39),
    WeatherPoint("kotli", "jhelum", 33.52, 73.90),
]

# Catchments upstream of each target node, for turning point weather into node inputs.
CATCHMENTS_OF_NODE = {
    "tarbela": ["upper_indus"],
    "warsak": ["kabul"],
    "mangla": ["jhelum"],
    "jinnah": ["upper_indus", "kabul"],
    "chashma": ["upper_indus", "kabul", "jhelum"],
}
