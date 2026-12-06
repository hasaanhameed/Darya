"""Build the river reaches from HydroRIVERS and load them into `reaches` (ADR-025).

Downloads HydroRIVERS v1.0 Asia once into data/hydrorivers/raw/. Node coordinates and GloFAS upstream
areas come from app/ingest/glofas/node_grid_cells.csv; the node pairs from
app/ingest/hydrorivers/reach_edges.csv.

Writes for review, in data/hydrorivers/processed/:
  node_segments.csv  each node's river segment, with its upstream area next to GloFAS's
  reaches.csv        length, strip area and end type of each reach
  reaches.geojson    centerlines and strips, to view on a map (e.g. geojson.io or QGIS)

Run from apps/backend:
    python -m scripts.build_reaches --dry-run   # review files only
    python -m scripts.build_reaches             # also write the reaches to the database
"""

import argparse
import asyncio
from pathlib import Path

import geopandas as gpd
import httpx
import pandas as pd

from app.core.database import SessionLocal, engine
from app.ingest.hydrorivers.load_to_db import load_reaches
from app.ingest.hydrorivers.reach_builder import build_reaches, snap_nodes_to_rivers

REPO_ROOT = Path(__file__).resolve().parents[3]
APP_INGEST = Path(__file__).resolve().parents[1] / "app" / "ingest"
HYDRORIVERS_URL = "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip"
HYDRORIVERS_ZIP = REPO_ROOT / "data" / "hydrorivers" / "raw" / "HydroRIVERS_v10_as_shp.zip"
SHAPEFILE_IN_ZIP = "HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp"
PROCESSED_DIR = REPO_ROOT / "data" / "hydrorivers" / "processed"
BBOX = (66, 24, 76, 36)  # west, south, east, north: every node, with room to spare
# Nodes whose segment a person chose after checking the map: node_id -> HYRIV_ID.
MANUAL_SEGMENTS: dict[str, int] = {
    # The barrage is just below the Chenab-Sutlej junction; the search picks the Chenab above it.
    "panjnad": 40716478,
}


def download_hydrorivers(path: Path) -> None:
    print(f"Downloading HydroRIVERS Asia (~380 MB) to {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    with httpx.stream("GET", HYDRORIVERS_URL, follow_redirects=True, timeout=60) as response:
        response.raise_for_status()
        with partial.open("wb") as file:
            for chunk in response.iter_bytes():
                file.write(chunk)
    partial.rename(path)


def read_rivers(path: Path) -> gpd.GeoDataFrame:
    rivers = gpd.read_file(f"zip://{path}!{SHAPEFILE_IN_ZIP}", bbox=BBOX)
    return rivers[["HYRIV_ID", "NEXT_DOWN", "UPLAND_SKM", "geometry"]]


def write_review_files(rivers: gpd.GeoDataFrame, nodes: pd.DataFrame, reaches: gpd.GeoDataFrame) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    segments = snap_nodes_to_rivers(rivers, nodes, MANUAL_SEGMENTS).merge(
        nodes[["node_id", "upstream_area_km2"]].rename(columns={"upstream_area_km2": "glofas_upstream_km2"})
    )
    segments["upland_vs_glofas_pct"] = (100 * (segments["upland_km2"] / segments["glofas_upstream_km2"] - 1)).round(1)
    segments.to_csv(PROCESSED_DIR / "node_segments.csv", index=False)
    print(segments.to_string(index=False))

    summary = reaches.drop(columns=["centerline", "strip"]).round(1)
    summary.to_csv(PROCESSED_DIR / "reaches.csv", index=False)
    print(summary.to_string(index=False))

    reaches.drop(columns=["centerline"]).to_file(PROCESSED_DIR / "reaches.geojson", driver="GeoJSON")
    print(f"Review files in {PROCESSED_DIR}")


async def load_into_database(reaches: gpd.GeoDataFrame) -> int:
    async with SessionLocal() as session:
        written = await load_reaches(session, reaches)
    await engine.dispose()
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="write the review files only")
    args = parser.parse_args()

    if not HYDRORIVERS_ZIP.exists():
        download_hydrorivers(HYDRORIVERS_ZIP)
    rivers = read_rivers(HYDRORIVERS_ZIP)
    nodes = pd.read_csv(APP_INGEST / "glofas" / "node_grid_cells.csv").rename(
        columns={"node_lat": "lat", "node_lon": "lon"}
    )
    edges = pd.read_csv(APP_INGEST / "hydrorivers" / "reach_edges.csv")

    reaches = build_reaches(rivers, nodes, edges, MANUAL_SEGMENTS)
    write_review_files(rivers, nodes, reaches)

    if not args.dry_run:
        written = asyncio.run(load_into_database(reaches))
        print(f"Loaded {written} reaches into reaches")


if __name__ == "__main__":
    main()
