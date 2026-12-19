"""Turn the hourly Open-Meteo files into daily values per point (UTC days)."""

import json
from pathlib import Path

import pandas as pd

from app.ingest.openmeteo.catchment_points import POINTS

DAILY_RULES = {
    "temperature_2m": ("temperature_c", "mean"),
    "snowfall": ("snowfall_cm", "sum"),
    "snow_depth": ("snow_depth_m", "mean"),
    "precipitation": ("rain_mm", "sum"),
    "precipitation_previous_day1": ("rain_forecast_day1_mm", "sum"),
    "precipitation_previous_day2": ("rain_forecast_day2_mm", "sum"),
    "precipitation_previous_day3": ("rain_forecast_day3_mm", "sum"),
}


def daily_from_file(path: Path, catchment: str, point: str) -> pd.DataFrame:
    """One row per day with one column per variable. A day with any missing hour is left empty (no partial days)."""
    hourly = json.loads(path.read_text())["hourly"]
    frame = pd.DataFrame(hourly).assign(time=lambda f: pd.to_datetime(f["time"])).set_index("time")
    columns = {}
    for source, (name, how) in DAILY_RULES.items():
        if source in frame:
            grouped = frame[source].groupby(frame.index.floor("D"))
            complete = grouped.count() == 24
            columns[name] = getattr(grouped, how)().where(complete)
    daily = pd.DataFrame(columns)
    daily.index.name = "date"
    return daily.reset_index().assign(point=point, catchment=catchment)


def build_daily_table(product: str, folder: Path) -> pd.DataFrame:
    parts = []
    for point in POINTS:
        for path in sorted(folder.glob(f"{product}_{point.key}_*.json")):
            parts.append(daily_from_file(path, point.catchment, point.key))
    return pd.concat(parts, ignore_index=True).sort_values(["point", "date"]).reset_index(drop=True)
