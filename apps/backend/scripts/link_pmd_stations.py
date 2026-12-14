"""Link every PMD rain station to the nodes its rain drains to (ADR-049).

Needs data/glofas/raw/ldd_glofas_v4_0.nc (see scripts/build_node_catchments.py) and the stations
in app/ingest/pmd/rain_stations.csv. Re-run it after every `ingest_pmd` load, because replacing
rain_stations also deletes the links.

Run from apps/backend:
    python -m scripts.link_pmd_stations --dry-run   # write data/pmd/processed/station_links_review.csv, no database
    python -m scripts.link_pmd_stations             # also replace rain_station_nodes in the database
"""

import argparse
import asyncio
from pathlib import Path

import pandas as pd

from app.core.database import SessionLocal, engine
from app.ingest.imerg.catchment_builder import read_ldd, trace_catchments
from app.ingest.pmd.load_to_db import load_station_links
from app.ingest.pmd.station_linker import link_stations, review_stations
from app.ingest.pmd.station_names import read_station_catalog

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LDD_FILE = REPO_ROOT / "data" / "glofas" / "raw" / "ldd_glofas_v4_0.nc"
NODE_GRID_CELLS_FILE = Path(__file__).resolve().parents[1] / "app" / "ingest" / "glofas" / "node_grid_cells.csv"
REVIEW_FILE = REPO_ROOT / "data" / "pmd" / "processed" / "station_links_review.csv"


def print_summary(review: pd.DataFrame, links: pd.DataFrame) -> None:
    linked = review["catchment_nodes"] > 0
    print(f"Stations: {len(review)}, linked to a node: {linked.sum()}, linked to none: {(~linked).sum()}")
    print(f"Links: {len(links)} ({(links['area_type'] == 'local').sum()} local, {(links['area_type'] == 'catchment').sum()} catchment)")
    print("Stations per local node:")
    print(review["local_node"].value_counts().sort_index().to_string())
    print(f"Near a catchment edge (check these coordinates first): {review['near_catchment_edge'].sum()}")
    print(f"Basin tag disagrees with the link: {review['basin_tag_disagrees'].sum()}")
    for _, station in review[review["basin_tag_disagrees"]].iterrows():
        print(f"  {station['name']}: tagged {station['basin']}, local node {station['local_node']}")


async def load_into_database(links: pd.DataFrame) -> int:
    async with SessionLocal() as session:
        inserted = await load_station_links(session, links)
    await engine.dispose()
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ldd-file", type=Path, default=DEFAULT_LDD_FILE)
    parser.add_argument("--dry-run", action="store_true", help="write the review file instead of loading the database")
    args = parser.parse_args()

    stations = read_station_catalog()
    catchment_cells = trace_catchments(read_ldd(args.ldd_file), pd.read_csv(NODE_GRID_CELLS_FILE))
    links = link_stations(stations, catchment_cells)
    review = review_stations(stations, links, catchment_cells)
    print_summary(review, links)

    REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    review.to_csv(REVIEW_FILE, index=False)
    print(f"Review file: {REVIEW_FILE}")

    if not args.dry_run:
        inserted = asyncio.run(load_into_database(links))
        print(f"Loaded {inserted} links into rain_station_nodes")


if __name__ == "__main__":
    main()
