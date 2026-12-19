"""Download hourly weather from Open-Meteo, one file per point, product and year, skipping files we already have.

Two products, both without a key (ADR-047):
- `era5seamless`: the archive API; ERA5-Land for temperature and snow depth, ERA5 for snowfall and precipitation
  (ERA5-Land alone has no hourly snowfall or precipitation in Open-Meteo).
- `ifs_previous`: the previous-runs API, ECMWF IFS precipitation as forecast 1, 2 and 3 days earlier (from 2024).
"""

import json
import time
from pathlib import Path

import requests

from app.ingest.openmeteo.catchment_points import WeatherPoint

PRODUCTS = {
    "era5seamless": {"url": "https://archive-api.open-meteo.com/v1/archive",
                     "hourly": "temperature_2m,snowfall,snow_depth,precipitation", "models": "era5_seamless"},
    "ifs_previous": {"url": "https://previous-runs-api.open-meteo.com/v1/forecast",
                     "hourly": "precipitation_previous_day1,precipitation_previous_day2,precipitation_previous_day3",
                     "models": "ecmwf_ifs025"},
}
PAUSE_SECONDS = 1.0
RETRIES = 5


def fetch_file(product: str, point: WeatherPoint, year: int, last_day: str, folder: Path) -> Path:
    """Download one year (up to `last_day` in the final year) unless the file is already in `folder`."""
    target = folder / f"{product}_{point.key}_{year}.json"
    if target.exists():
        return target
    end = min(f"{year}-12-31", last_day)
    spec = PRODUCTS[product]
    params = {"latitude": point.latitude, "longitude": point.longitude, "start_date": f"{year}-01-01", "end_date": end,
              "hourly": spec["hourly"], "models": spec["models"], "timezone": "UTC"}
    for attempt in range(RETRIES):
        response = requests.get(spec["url"], params=params, timeout=120)
        if response.status_code == 200:
            folder.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(target.name + ".part")
            partial.write_text(json.dumps(response.json()))
            partial.replace(target)
            time.sleep(PAUSE_SECONDS)
            return target
        if response.status_code == 429:
            time.sleep(30 * (attempt + 1))
            continue
        raise RuntimeError(f"Open-Meteo returned {response.status_code} for {target.name}: {response.text[:200]}")
    raise RuntimeError(f"Open-Meteo kept rate-limiting {target.name}")
