"""Read PMD rain stations and rainfall from the dev database into a local cache.

Only reads. Rows with any "exclude" flag (docs/DATA.md, PMD flags) are dropped here,
so every experiment uses the same clean set.

Run: python experiments/virtual_sensors/extract_data.py
"""

import asyncio
import os
from pathlib import Path

import asyncpg
import pandas as pd
from dotenv import dotenv_values

CACHE_DIR = Path("C:/Darya/data/derived/virtual_sensors")
ENV_FILE = Path("C:/Darya/apps/backend/.env")

EXCLUDE_FLAGS = [
    "missing_marker",
    "not_numeric",
    "suspect_negative",
    "month_has_impossible_day",
    "duplicate_conflict",
    "not_gauge_precision",
    "extreme_rainfall",  # 5 values awaiting manual check; one (Moenjodaro 990 mm) is clearly wrong
]


async def read_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    url = dotenv_values(ENV_FILE)["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url, statement_cache_size=0)
    try:
        stations = await conn.fetch("select id, name, lat, lon, province, basin from rain_stations")
        rain = await conn.fetch(
            """
            select station_id, observed_on, rainfall_mm
            from pmd_rainfall
            where rainfall_mm is not null
              and not (flags && $1::varchar[])
            """,
            EXCLUDE_FLAGS,
        )
    finally:
        await conn.close()
    stations_df = pd.DataFrame([dict(r) for r in stations])
    rain_df = pd.DataFrame([dict(r) for r in rain])
    return stations_df, rain_df


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    stations, rain = asyncio.run(read_tables())
    rain["observed_on"] = pd.to_datetime(rain["observed_on"])
    stations.to_csv(CACHE_DIR / "pmd_stations.csv", index=False)
    rain.to_pickle(CACHE_DIR / "pmd_rainfall_clean.pkl")
    print(f"stations: {len(stations)}, clean rain rows: {len(rain)}, "
          f"stations with rain: {rain.station_id.nunique()}, "
          f"{rain.observed_on.min().date()} to {rain.observed_on.max().date()}")


if __name__ == "__main__":
    os.chdir(Path(__file__).parent)
    main()
