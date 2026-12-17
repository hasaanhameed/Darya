"""Build the gauge-off simulation for the dashboard (ADR-056).

Reads ffc_daily_flows, hides one gauge at a time, and writes the estimates, the new forecasts and their measured
errors to data/derived/gauge_off/. The database is not changed. Restart the API afterwards.

Run from apps/backend, after scripts.build_forecasts:
    python -m scripts.build_gauge_off
"""

import asyncio
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat

import pandas as pd

from app.core.config import settings
from app.forecast.gauge_off import (
    SIMULATED_GAUGES,
    GaugeEstimator,
    estimate_errors,
    estimate_gauge,
    forecast_errors,
    forecast_gauge_off,
    input_gauges,
)
from app.forecast.graph_ridge import build_panel, skill_table
from app.forecast.reference_tables import read_flood_limits, read_river_edges
from app.twin.usable_values import drop_flagged_values
from scripts.build_forecasts import read_rows


GAUGES_AT_ONCE = 6


def simulate_gauge(gauge: str, panel: pd.DataFrame, edges: pd.DataFrame, low_limits: pd.Series) -> tuple:
    """The estimates, forecasts and forecast skill with `gauge` off."""
    estimator = GaugeEstimator(panel, gauge, edges)
    estimates = estimate_gauge(panel, gauge, estimator)
    forecasts = forecast_gauge_off(panel, edges, gauge, estimator)
    print(f"{gauge} done", flush=True)
    return estimates, forecasts, skill_table(forecasts, low_limits).assign(gauge_id=gauge)


def main() -> None:
    panel = build_panel(drop_flagged_values(asyncio.run(read_rows()), ["inflow_cfs", "outflow_cfs"]))
    edges = read_river_edges()
    low_limits = read_flood_limits()["low_cfs"]
    with ProcessPoolExecutor(GAUGES_AT_ONCE) as pool:
        results = pool.map(simulate_gauge, SIMULATED_GAUGES, repeat(panel), repeat(edges), repeat(low_limits))
        estimates, forecasts, skills = zip(*results)

    errors = estimate_errors(pd.concat(estimates))
    errors["gauges_used"] = [len(input_gauges(panel, gauge)) for gauge in errors["gauge_id"]]
    tables = {
        "estimates": pd.concat(estimates),
        "forecasts": pd.concat(forecasts),
        "skill": pd.concat(skills),
        "estimate_errors": errors,
        "forecast_errors": forecast_errors(pd.concat(forecasts)),
    }
    settings.gauge_off_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(settings.gauge_off_dir / f"{name}.csv", index=False)
    print(tables["estimate_errors"].round(1).to_string(index=False))
    print(tables["forecast_errors"].round(1).to_string(index=False))
    print(f"Wrote {len(tables)} files to {settings.gauge_off_dir}")


if __name__ == "__main__":
    main()
