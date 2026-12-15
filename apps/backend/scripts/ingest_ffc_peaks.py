"""Read, flag and load the FFC annual peak flows, transcribed from the annual reports (ADR-050).

The transcription (data/ffc/transcribed/annual_peaks.csv) was copied by hand from the peak tables
in the 2023 and 2025 FFC annual reports (data/ffc/raw/annual_reports/). See docs/DATA.md.
Most years are printed in both editions; one row per node and year is kept.

Run from apps/backend:
    python -m scripts.ingest_ffc_peaks --dry-run     # write data/ffc/processed/peaks_review.csv, no database
    python -m scripts.ingest_ffc_peaks               # also replace ffc_annual_peaks in the database
"""

import argparse
import asyncio
from pathlib import Path

import pandas as pd

from app.core.database import SessionLocal, engine
from app.ingest.ffc.cleaning import clean_rows
from app.ingest.ffc.load_to_db import load_rows
from app.ingest.ffc.peaks_reader import add_numbers_and_dates, read_transcription
from app.ingest.ffc.site_names import add_node_ids

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = REPO_ROOT / "data" / "ffc"
REACH_EDGES_FILE = REPO_ROOT / "apps" / "backend" / "app" / "ingest" / "hydrorivers" / "reach_edges.csv"


def print_summary(reviewed: pd.DataFrame, rows: pd.DataFrame, skipped_sites: list[str]) -> None:
    print(f"Values read: {len(reviewed)} (both report editions)")
    print(f"Rows kept, one per node and year: {len(rows)} "
          f"({rows['node_id'].nunique()} nodes, years {rows['year'].min()} to {rows['year'].max()})")
    print("Kept rows per report edition:")
    print(rows["report_edition"].value_counts().sort_index().to_string())
    print(f"Rows with no flags: {(rows['flags'].str.len() == 0).sum()}")
    print("Rows per flag:")
    print(rows["flags"].explode().dropna().value_counts().sort_index().to_string())
    if skipped_sites:
        print(f"Sites skipped (not our nodes): {', '.join(skipped_sites)}")


async def load_into_database(rows: pd.DataFrame) -> int:
    async with SessionLocal() as session:
        inserted = await load_rows(session, rows)
    await engine.dispose()
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="the data/ffc folder")
    parser.add_argument("--dry-run", action="store_true", help="write the review file instead of loading the database")
    args = parser.parse_args()

    transcription = add_node_ids(read_transcription(args.data_dir / "transcribed" / "annual_peaks.csv"))
    skipped_sites = sorted(transcription.loc[transcription["node_id"].isna(), "site_as_written"].unique())
    peaks = add_numbers_and_dates(transcription[transcription["node_id"].notna()])
    rows, reviewed = clean_rows(peaks, pd.read_csv(REACH_EDGES_FILE))
    print_summary(reviewed, rows, skipped_sites)

    # the review file lists both editions of each year, with `kept` marking the one stored
    review_folder = args.data_dir / "processed"
    review_folder.mkdir(parents=True, exist_ok=True)
    reviewed.assign(flags=reviewed["flags"].str.join(";")).to_csv(review_folder / "peaks_review.csv", index=False)
    print(f"Review file: {review_folder / 'peaks_review.csv'}")

    if not args.dry_run:
        # reading and flagging above are blocking pandas work, so only the database step runs async
        inserted = asyncio.run(load_into_database(rows))
        print(f"Loaded {inserted} rows into ffc_annual_peaks")


if __name__ == "__main__":
    main()
