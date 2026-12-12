"""Download Open-Meteo weather for the 16 catchment points and write the daily tables (ADR-047).

From apps/backend: python -m scripts.ingest_openmeteo [--last-day 2026-11-30]
Raw files go to data/openmeteo/raw/ and are reused on a rerun. Daily tables go to data/derived/openmeteo/.
No key or account is needed.
"""

import argparse
from pathlib import Path

from app.ingest.openmeteo.catchment_points import POINTS
from app.ingest.openmeteo.daily_tables import build_daily_table
from app.ingest.openmeteo.file_downloader import fetch_file

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "openmeteo" / "raw"
DERIVED_DIR = REPO_ROOT / "data" / "derived" / "openmeteo"
FIRST_YEAR = {"era5land": 2021, "ifs_previous": 2024}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--last-day", default="2026-11-30")
    last_day = parser.parse_args().last_day
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    for product, first_year in FIRST_YEAR.items():
        for point in POINTS:
            for year in range(first_year, int(last_day[:4]) + 1):
                fetch_file(product, point, year, last_day, RAW_DIR)
            print(f"{product} {point.key} done", flush=True)
        table = build_daily_table(product, RAW_DIR)
        table.to_csv(DERIVED_DIR / f"{product}_daily.csv", index=False)
        print(f"{product}: {len(table)} daily rows, {table['date'].min()} to {table['date'].max()}", flush=True)


if __name__ == "__main__":
    main()
