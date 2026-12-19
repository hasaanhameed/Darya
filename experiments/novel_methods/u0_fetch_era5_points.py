"""U0: fetch ERA5 daily rain at the 120 PMD gauge points (Open-Meteo archive API), for the ungauged-region tests.

ERA5 is a global reanalysis: it has a value everywhere, including where no gauge exists. That makes it the
natural partner for gauges in empty regions. Days are local (Asia/Karachi) calendar days; U1 checks which day
offset lines ERA5 up with the PMD reporting day, on training years only.

Writes C:/Darya/data/derived/novel_methods/era5_pmd_points.csv (derived data, not in git): date, station_id,
era5_rain_mm. Re-running skips stations already fetched.
Run from this folder: python u0_fetch_era5_points.py
"""

import time
from pathlib import Path

import pandas as pd
import requests

STATIONS = Path("C:/Darya/data/derived/virtual_sensors/pmd_stations.csv")
OUT_DIR = Path("C:/Darya/data/derived/novel_methods/era5_points")
OUT_FILE = Path("C:/Darya/data/derived/novel_methods/era5_pmd_points.csv")
URL = "https://archive-api.open-meteo.com/v1/archive"


def fetch(lat, lon):
    params = {"latitude": lat, "longitude": lon, "start_date": "1981-01-01", "end_date": "2015-12-31",
              "daily": "precipitation_sum", "timezone": "Asia/Karachi", "models": "era5"}
    for attempt in range(15):
        response = requests.get(URL, params=params, timeout=120)
        if response.status_code == 200:
            daily = response.json()["daily"]
            return pd.DataFrame({"date": daily["time"], "era5_rain_mm": daily["precipitation_sum"]})
        print("waiting:", response.text[:100], flush=True)
        time.sleep(300)  # the free API has an hourly limit: wait and retry
    response.raise_for_status()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stations = pd.read_csv(STATIONS)
    for row in stations.itertuples():
        path = OUT_DIR / f"{row.id}.csv"
        if path.exists():
            continue
        fetch(row.lat, row.lon).assign(station_id=row.id).to_csv(path, index=False)
        print("fetched", row.id, flush=True)
        time.sleep(1)
    table = pd.concat([pd.read_csv(OUT_DIR / f"{sid}.csv") for sid in stations["id"]], ignore_index=True)
    table.to_csv(OUT_FILE, index=False)
    print(len(table), "rows")


if __name__ == "__main__":
    main()
