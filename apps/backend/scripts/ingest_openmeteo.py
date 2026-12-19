"""Download Open-Meteo weather for the 16 catchment points and write the daily tables (ADR-047).

From apps/backend: python -m scripts.ingest_openmeteo [--last-day 2026-11-30]
Raw files go to data/openmeteo/raw/ and are reused on a rerun. Daily tables go to data/derived/openmeteo/.
No key or account is needed.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.ingest.openmeteo.catchment_points import POINTS
from app.ingest.openmeteo.daily_tables import build_daily_table
from app.ingest.openmeteo.file_downloader import fetch_file

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "openmeteo" / "raw"
DERIVED_DIR = REPO_ROOT / "data" / "derived" / "openmeteo"
FIRST_YEAR = {"era5seamless": 2000, "ifs_previous": 2024}      # 2000 on: spin-up and weather years for R7
WORKERS = 4


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--last-day", default="2026-11-30")
    last_day = parser.parse_args().last_day
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    for product, first_year in FIRST_YEAR.items():
        jobs = [(point, year) for point in POINTS for year in range(first_year, int(last_day[:4]) + 1)]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for done, _ in enumerate(pool.map(lambda job: fetch_file(product, job[0], job[1], last_day, RAW_DIR), jobs), 1):
                if done % 10 == 0:
                    print(f"{product}: {done}/{len(jobs)} files", flush=True)
        table = build_daily_table(product, RAW_DIR)
        table.to_csv(DERIVED_DIR / f"{product}_daily.csv", index=False)
        print(f"{product}: {len(table)} daily rows, {table['date'].min()} to {table['date'].max()}", flush=True)


if __name__ == "__main__":
    main()
