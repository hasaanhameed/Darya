"""Write the long table to a CSV named after its content hash, plus a manifest (plan E0, step 6)."""

import hashlib
import json
from pathlib import Path

import pandas as pd


def to_csv_bytes(long: pd.DataFrame) -> bytes:
    """The table as CSV text. Timestamps are written in ISO format, so the bytes are always the same."""
    table = long.assign(
        date=long["date"].dt.strftime("%Y-%m-%d"),
        available_at=long["available_at"].map(pd.Timestamp.isoformat),
        ingested_at=long["ingested_at"].map(pd.Timestamp.isoformat),
    )
    return table.to_csv(index=False, lineterminator="\n").encode("utf-8")


def freeze(long: pd.DataFrame, out_dir: Path) -> tuple[Path, str]:
    """Save the table as observations_<first 12 hash characters>.csv and return its path and full hash."""
    content = to_csv_bytes(long)
    sha256 = hashlib.sha256(content).hexdigest()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"observations_{sha256[:12]}.csv"
    path.write_bytes(content)
    return path, sha256


def read_frozen(path: Path) -> pd.DataFrame:
    """Read a frozen table back with the same column types it was written with."""
    long = pd.read_csv(path, parse_dates=["date"], keep_default_na=False, na_values={"value": [""]})
    long["available_at"] = pd.to_datetime(long["available_at"], utc=True)
    long["ingested_at"] = pd.to_datetime(long["ingested_at"], utc=True, format="ISO8601")
    return long


def write_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8")
