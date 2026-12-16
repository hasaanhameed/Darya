"""Read GloFAS discharge and Sentinel-1 reach water from the dev database into local caches for the benchmark.

Only reads. FFC daily flows come from the existing cache (experiments/virtual_sensors/extract_ffc_flows.py).

Run: python experiments/ffc_benchmark/extract_inputs.py
"""

import asyncio
from pathlib import Path

import asyncpg
import pandas as pd
from dotenv import dotenv_values

CACHE_DIR = Path("C:/Darya/data/derived/ffc_benchmark")
ENV_FILE = Path("C:/Darya/apps/backend/.env")

GLOFAS_SQL = """
select node_id, observed_on, discharge_m3s, product_type
from glofas_discharge
where extract(month from observed_on) between 6 and 10 and observed_on >= '2015-01-01' and observed_on < '2024-01-01'
  and not ('missing_value' = any(flags))
"""
WATER_SQL = """
select w.reach_id, r.upstream_node_id, r.downstream_node_id, w.acquired_at, w.covered_fraction,
       w.water_area_km2, w.flood_area_km2, w.flags
from sentinel1_reach_water w join reaches r on r.id = w.reach_id
"""


async def fetch(sql: str) -> pd.DataFrame:
    url = dotenv_values(ENV_FILE)["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url, statement_cache_size=0)
    try:
        rows = await conn.fetch(sql)
    finally:
        await conn.close()
    return pd.DataFrame([dict(r) for r in rows])


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    glofas = asyncio.run(fetch(GLOFAS_SQL)).sort_values(["node_id", "observed_on"])
    glofas.to_csv(CACHE_DIR / "glofas_flood_seasons.csv", index=False)
    print(f"glofas: {len(glofas)} rows, {glofas.node_id.nunique()} nodes")
    water = asyncio.run(fetch(WATER_SQL)).sort_values(["reach_id", "acquired_at"])
    water.to_csv(CACHE_DIR / "sentinel1_reach_water.csv", index=False)
    print(f"sentinel-1: {len(water)} rows, {water.reach_id.nunique()} reaches")


if __name__ == "__main__":
    main()
