"""Build the out-of-sample graph-ridge forecasts and their measured skill (ADR-053).

Reads ffc_daily_flows, makes 1-3 day inflow forecasts for every FFC node and flood-season day, each from a
model trained without that season, and replaces the forecasts and forecast_skill tables. Takes about a minute.

Run from apps/backend:
    python -m scripts.build_forecasts --dry-run    # print the skill table, no database writes
    python -m scripts.build_forecasts              # also replace forecasts and forecast_skill
"""

import argparse
import asyncio

import pandas as pd

from app.core.database import SessionLocal, engine
from app.forecast.graph_ridge import LEADS, build_panel, forecast_all, skill_table
from app.forecast.load_to_db import load_forecasts, read_ffc_flows
from app.forecast.reference_tables import read_flood_limits, read_river_edges
from app.twin.usable_values import drop_flagged_values


async def read_rows() -> pd.DataFrame:
    async with SessionLocal() as session:
        rows = await read_ffc_flows(session)
    await engine.dispose()
    return rows


async def write_rows(forecasts: pd.DataFrame, skill: pd.DataFrame) -> int:
    async with SessionLocal() as session:
        inserted = await load_forecasts(session, forecasts, skill)
    await engine.dispose()
    return inserted


def print_summary(forecasts: pd.DataFrame, skill: pd.DataFrame) -> None:
    print(f"Forecasts: {len(forecasts)} ({forecasts.node_id.nunique()} nodes, leads {LEADS}, "
          f"seasons {sorted(forecasts.season.unique())})")
    print("Served model per row:")
    print(forecasts.model.value_counts().to_string())
    print("\npNSE of the served forecasts against persistence, held-out seasons (0 = as good as persistence):")
    print(skill.pivot(index="node_id", columns="lead_days", values="served_pnse").round(2).to_string())
    print("\nMedian across nodes:")
    columns = ["served_pnse", "ridge_pnse", "range_coverage", "flood_range_coverage"]
    print(skill.groupby("lead_days")[columns].median().round(2).to_string())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="print the skill table instead of loading the database")
    args = parser.parse_args()

    panel_rows = drop_flagged_values(asyncio.run(read_rows()), ["inflow_cfs", "outflow_cfs"])
    forecasts = forecast_all(build_panel(panel_rows), read_river_edges())
    skill = skill_table(forecasts, read_flood_limits()["low_cfs"])
    print_summary(forecasts, skill)

    if not args.dry_run:
        inserted = asyncio.run(write_rows(forecasts, skill))
        print(f"\nLoaded {inserted} rows into forecasts and {len(skill)} into forecast_skill")


if __name__ == "__main__":
    main()
