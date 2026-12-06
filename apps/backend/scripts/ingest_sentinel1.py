"""Measure water and flooded area in every reach on each Sentinel-1 pass, through Earth Engine (ADR-027).

Needs GEE_PROJECT in apps/backend/.env and a login from `earthengine authenticate`, and the reaches in
the database (python -m scripts.build_reaches). Works one month at a time and loads each month as soon
as it is measured, so a failure loses only the month in progress; re-running a range is safe.

Run from apps/backend:
    python -m scripts.ingest_sentinel1 --start 2022-06-01 --end 2022-10-31 --dry-run   # review CSV only
    python -m scripts.ingest_sentinel1 --start 2022-06-01 --end 2022-10-31             # also load the DB
"""

import argparse
import asyncio
import datetime as dt
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd
from geoalchemy2.shape import to_shape
from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.ingest.imerg.request_builder import split_into_months
from app.ingest.sentinel1.cleaning import build_water_rows
from app.ingest.sentinel1.earth_engine_reader import connect, list_scenes, vv_histograms, water_areas
from app.ingest.sentinel1.load_to_db import load_rows
from app.ingest.sentinel1.pass_grouper import group_passes, passes_over_strip
from app.ingest.sentinel1.water_threshold import choose_threshold
from app.models import Reach

REPO_ROOT = Path(__file__).resolve().parents[3]
REVIEW_FILE = REPO_ROOT / "data" / "sentinel1" / "processed" / "review.csv"
PARALLEL_REACHES = 4  # one-pass Earth Engine requests in flight at once


async def read_reaches() -> pd.DataFrame:
    async with SessionLocal() as session:
        reaches = (await session.scalars(select(Reach).order_by(Reach.id))).all()
    await engine.dispose()
    return pd.DataFrame({
        "reach_id": [reach.id for reach in reaches],
        "strip_area_km2": [reach.strip_area_km2 for reach in reaches],
        "strip": [to_shape(reach.strip) for reach in reaches],
    })


def measure_reach(reach, passes: pd.DataFrame) -> pd.DataFrame:
    """Threshold and areas for every pass over one reach (two Earth Engine requests)."""
    over = passes_over_strip(passes, reach.strip)
    if over.empty:
        return pd.DataFrame()
    histograms = vv_histograms(reach.strip, over)
    thresholds = pd.DataFrame(
        [(pass_id, *choose_threshold(histogram)) for pass_id, histogram in histograms.groupby("pass_id")],
        columns=["pass_id", "threshold_db", "threshold_fallback"],
    )
    over = over.merge(thresholds, on="pass_id")
    return over.merge(water_areas(reach.strip, over), on="pass_id").assign(
        reach_id=reach.reach_id, strip_area_km2=reach.strip_area_km2
    )


def measure_month(reaches: pd.DataFrame, first: dt.date, last: dt.date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(scenes, water rows) for one month."""
    west, south, east, north = gpd.GeoSeries(reaches["strip"]).total_bounds
    scenes = list_scenes(ee.Geometry.Rectangle([west, south, east, north]), first, last)
    if scenes.empty:
        return scenes, pd.DataFrame()
    passes = group_passes(scenes)
    with ThreadPoolExecutor(PARALLEL_REACHES) as pool:
        measured = list(pool.map(lambda reach: measure_reach(reach, passes), reaches.itertuples()))
    rows = build_water_rows(pd.concat(measured, ignore_index=True))
    used = set(rows["scene_ids"].explode())
    return scenes[scenes["scene_id"].isin(used)], rows


def print_summary(rows: pd.DataFrame) -> None:
    print(f"Rows: {len(rows)} ({rows['reach_id'].nunique()} reaches, {rows['pass_id'].nunique()} passes, "
          f"{rows['acquired_at'].min():%Y-%m-%d} to {rows['acquired_at'].max():%Y-%m-%d})")
    print("Rows per flag:")
    print(rows["flags"].explode().value_counts().to_string() if rows["flags"].str.len().any() else "(none)")


def write_review_file(rows: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows.assign(flags=rows["flags"].str.join(";"), scene_ids=rows["scene_ids"].str.join(";")).to_csv(path, index=False)


async def load_into_database(scenes: pd.DataFrame, rows: pd.DataFrame, start: dt.date, end: dt.date) -> int:
    async with SessionLocal() as session:
        inserted = await load_rows(session, scenes, rows, start, end)
    await engine.dispose()
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=dt.date.fromisoformat, required=True, help="first day (YYYY-MM-DD)")
    parser.add_argument("--end", type=dt.date.fromisoformat, required=True, help="last day (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true", help="write a review CSV instead of loading the database")
    args = parser.parse_args()

    if not settings.gee_project:
        sys.exit("GEE_PROJECT is not set in apps/backend/.env (see .env.example)")
    reaches = asyncio.run(read_reaches())
    if reaches.empty:
        sys.exit("No reaches in the database; run: python -m scripts.build_reaches")
    connect(settings.gee_project)

    all_rows = []
    for first, last in split_into_months(args.start, args.end):
        scenes, rows = measure_month(reaches, first, last)
        message = f"{first:%Y-%m}: {len(scenes)} scenes, {len(rows)} reach-pass rows"
        if not args.dry_run:
            asyncio.run(load_into_database(scenes, rows, first, last))
            message += " (loaded)"
        print(message, flush=True)
        all_rows.append(rows)
    rows = pd.concat(all_rows, ignore_index=True)
    if rows.empty:
        sys.exit("No Sentinel-1 passes over the reaches in this range")

    print_summary(rows)
    write_review_file(rows, REVIEW_FILE)
    print(f"Review file: {REVIEW_FILE}")


if __name__ == "__main__":
    main()
