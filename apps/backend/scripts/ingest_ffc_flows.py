"""Read, clean and load the daily flood-season flows of one FFC Annual Flood Report (ADR-051, ADR-052).

Download the report from ffc.gov.pk into data/ffc/raw/annual_reports/ first, and don't edit it.

Run from apps/backend:
    python -m scripts.ingest_ffc_flows <report.pdf> --dry-run   # write data/ffc/processed/daily_flows_<report>.csv only
    python -m scripts.ingest_ffc_flows <report.pdf>              # also replace this report's rows in ffc_daily_flows
"""

import argparse
import asyncio
from pathlib import Path

import pandas as pd

from app.core.database import SessionLocal, engine
from app.ingest.ffc.daily_flow_cleaning import clean_flows
from app.ingest.ffc.load_daily_flows import load_rows
from app.ingest.ffc.daily_flow_parser import read_report

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = REPO_ROOT / "data" / "ffc"


def print_summary(rows: pd.DataFrame) -> None:
    first, last = rows["observed_on"].min(), rows["observed_on"].max()
    expected_days = (last - first).days + 1
    days_per_node = rows.groupby("node_id").size()
    print(f"Rows: {len(rows)} ({len(days_per_node)} nodes, {first} to {last})")
    incomplete = days_per_node[days_per_node < expected_days]
    print(f"Nodes with missing days (of {expected_days}): {incomplete.to_dict() or 'none'}")
    print("Rows per flag:")
    print(rows["flags"].explode().value_counts().to_string() if rows["flags"].str.len().any() else "(none)")


def write_review_file(rows: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows.assign(flags=rows["flags"].str.join(";")).to_csv(path, index=False)


async def load_into_database(rows: pd.DataFrame) -> int:
    async with SessionLocal() as session:
        inserted = await load_rows(session, rows)
    await engine.dispose()
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("report", help="file name of the PDF in data/ffc/raw/annual_reports/")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--dry-run", action="store_true", help="write the review CSV without loading the database")
    args = parser.parse_args()

    report = args.data_dir / "raw" / "annual_reports" / args.report
    rows = clean_flows(read_report(report))
    print_summary(rows)

    review_file = args.data_dir / "processed" / f"daily_flows_{report.stem}.csv"
    write_review_file(rows, review_file)
    print(f"Review file: {review_file}")

    if not args.dry_run:
        # reading the PDF above is blocking work, so only the database step runs async
        print(f"Loaded {asyncio.run(load_into_database(rows))} rows into ffc_daily_flows")


if __name__ == "__main__":
    main()
