"""Read FFC daily flows (ffc_daily_flows, loaded on main on 2026-12-15) from the dev database into a local cache.

Only reads. A value is dropped (set empty) when its row carries a flag that marks that value as unusable
(docs/DATA.md, FFC daily flows): copied_*, suspect_* and not_numeric_* for the same field.
`date_from_row_order` rows are kept: the date comes from the row's position and is trusted.

Run: python experiments/virtual_sensors/extract_ffc_flows.py
"""

import asyncio
from pathlib import Path

import asyncpg
import pandas as pd
from dotenv import dotenv_values

CACHE_FILE = Path("C:/Darya/data/derived/virtual_sensors/ffc_daily_flows_clean.csv")
ENV_FILE = Path("C:/Darya/apps/backend/.env")
FIELDS = ["inflow_cfs", "outflow_cfs", "level_ft"]


async def read_rows() -> pd.DataFrame:
    url = dotenv_values(ENV_FILE)["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url, statement_cache_size=0)
    try:
        rows = await conn.fetch("select node_id, observed_on, inflow_cfs, outflow_cfs, level_ft, flags from ffc_daily_flows")
    finally:
        await conn.close()
    return pd.DataFrame([dict(r) for r in rows])


def drop_flagged_values(rows: pd.DataFrame) -> pd.DataFrame:
    clean = rows.copy()
    for field in FIELDS:
        bad = clean["flags"].apply(lambda flags: any(f in flags for f in
                                                     (f"copied_{field}", f"suspect_{field}", f"not_numeric_{field}")))
        clean.loc[bad, field] = None
        print(f"{field}: {int(bad.sum())} flagged values dropped")
    return clean.drop(columns="flags")


def main() -> None:
    rows = drop_flagged_values(asyncio.run(read_rows()))
    rows = rows.sort_values(["node_id", "observed_on"])
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(CACHE_FILE, index=False)
    print(f"{len(rows)} rows, {rows.node_id.nunique()} nodes, {rows.observed_on.min()} to {rows.observed_on.max()}")


if __name__ == "__main__":
    main()
