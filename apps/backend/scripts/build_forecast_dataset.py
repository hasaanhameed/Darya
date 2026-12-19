"""Build and freeze the as-of forecasting dataset from the database (plan E0, steps 1 and 6).

Reads daily_observations (WAPDA), glofas_discharge, imerg_rainfall and sentinel1_reach_water, turns them into one long table
with `available_at` times (app/forecast/reference/data_availability.csv), and writes it to
data/derived/forecast_dataset/observations_<hash>.csv. Later experiments read only that file.
A manifest with the hash, git commit and row counts goes to experiments/reports/E0/dataset_manifest.json.

Run from apps/backend:
    python -m scripts.build_forecast_dataset
"""

import asyncio
import datetime as dt
import subprocess
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import engine
from app.forecast.dataset_freeze import freeze, write_manifest
from app.forecast.long_table import build_long_table
from app.forecast.reference_tables import read_data_availability

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = REPO_ROOT / "data" / "derived" / "forecast_dataset"
MANIFEST_FILE = BACKEND_DIR / "experiments" / "reports" / "E0" / "dataset_manifest.json"

QUERIES = {
    "wapda": """
        select node_id, observed_on, level_ft, inflow_cfs, outflow_total_cfs, flags, ingested_at
        from daily_observations where source = 'wapda_hydel_synopsis'
    """,
    "glofas": """
        select node_id, observed_on, discharge_m3s, flags, ingested_at
        from glofas_discharge where system_version = 'version_4_0'
    """,
    "sentinel1": """
        select reach_id, acquired_at, covered_fraction, water_area_km2, flood_area_km2, flags, ingested_at
        from sentinel1_reach_water where true
    """,
    "imerg": """
        select node_id, observed_on, catchment_rainfall_mm, local_rainfall_mm, flags, ingested_at
        from imerg_rainfall where run = 'late'
    """,
}
YEARS = range(2015, dt.date.today().year + 1)
ATTEMPTS = 3  # the pooler connection sometimes drops during large reads, so each year is retried


async def read_year(query: str, year: int, date_column: str) -> pd.DataFrame:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            async with engine.connect() as connection:
                result = await connection.execute(
                    text(query + f" and extract(year from {date_column}) = :year"), {"year": year})
                return pd.DataFrame(result.mappings().all())
        except DBAPIError:
            if attempt == ATTEMPTS:
                raise
            print(f"  connection dropped reading {year}; retrying ({attempt}/{ATTEMPTS - 1})")
    raise AssertionError("unreachable")


async def read_tables() -> dict[str, pd.DataFrame]:
    """Each table, read one year at a time so a dropped connection only repeats one small read."""
    tables = {}
    for name, query in QUERIES.items():
        date_column = "acquired_at" if name == "sentinel1" else "observed_on"
        parts = [await read_year(query, year, date_column) for year in YEARS]
        tables[name] = pd.concat([part for part in parts if len(part)], ignore_index=True)
        print(f"Read {len(tables[name])} rows from {name}")
    await engine.dispose()
    return tables


def git_commit() -> str:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
    return commit + (" (uncommitted changes)" if dirty else "")


def main() -> None:
    started = time.perf_counter()
    tables = asyncio.run(read_tables())
    long = build_long_table(tables["wapda"], tables["glofas"], tables["imerg"], read_data_availability(),
                           tables["sentinel1"])
    path, sha256 = freeze(long, OUT_DIR)

    counts = long.groupby(["source", "variable"]).agg(
        rows=("value", "size"), excluded=("quality_flag", lambda flags: int((flags == "exclude").sum())),
        nodes=("node_id", "nunique"), first_date=("date", "min"), last_date=("date", "max"),
    )
    manifest = {
        "dataset_file": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "sha256": sha256,
        "rows": len(long),
        "built_at_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "run_seconds": round(time.perf_counter() - started, 1),
        "by_source_and_variable": {
            f"{source}/{variable}": {key: (value.date().isoformat() if isinstance(value, pd.Timestamp) else int(value))
                                     for key, value in row.items()}
            for (source, variable), row in counts.iterrows()
        },
    }
    write_manifest(MANIFEST_FILE, manifest)
    print(f"Wrote {len(long)} rows to {path}")
    print(f"sha256 {sha256}")
    print(counts.to_string())


if __name__ == "__main__":
    main()
