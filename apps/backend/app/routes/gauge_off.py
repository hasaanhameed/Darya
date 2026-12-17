import datetime as dt

from fastapi import APIRouter, Depends, HTTPException

from app.routes.dependencies import get_gauge_off_tables, get_store, replay_day
from app.routes.schemas import GaugeOffReport
from app.twin.gauge_off_store import GaugeOffTables
from app.twin.node_readings import value_on
from app.twin.replay_clock import issue_day
from app.twin.replay_store import ReplayStore

router = APIRouter(tags=["gauge-off simulation"])


def neighbours(store: ReplayStore, gauge: str, day: dt.date) -> list[dict]:
    """The stations next to `gauge` on the river, upstream ones first, with their real reading on `day`."""
    names = {node["id"]: node["name"] for node in store.network["nodes"]}
    upstream = [(r["from_node_id"], "upstream") for r in store.network["reaches"] if r["to_node_id"] == gauge]
    downstream = [(r["to_node_id"], "downstream") for r in store.network["reaches"] if r["from_node_id"] == gauge]
    return [{"node_id": node_id, "name": names[node_id], "position": position,
             "inflow_cfs": value_on(store.measured_lookup, node_id, "inflow_cfs", day)}
            for node_id, position in upstream + downstream]


def estimate_on(store: ReplayStore, tables: GaugeOffTables, gauge: str, day: dt.date) -> dict | None:
    estimate = tables.estimates[tables.estimates.observed_on == day]
    if estimate.empty:
        return None
    errors = tables.estimate_errors.iloc[0]
    return {
        **estimate.iloc[0][["flow_cfs", "low_cfs", "high_cfs"]].to_dict(),
        "measured_cfs": value_on(store.measured_lookup, gauge, "inflow_cfs", day),
        **errors[["typical_error_pct", "high_flow_bias_pct", "seasons", "gauges_used"]].to_dict(),
        "neighbours": neighbours(store, gauge, day),
    }


def affected_stations(store: ReplayStore, tables: GaugeOffTables, gauge: str, day: dt.date) -> list[dict]:
    """Every station whose forecast reads `gauge`. Its forecast is empty on days the dashboard has none for it."""
    names = {node["id"]: node["name"] for node in store.network["nodes"]}
    issued = tables.forecasts[tables.forecasts.issued_on == issue_day(day)]
    issued = issued.merge(tables.forecast_errors, on=["gauge_id", "node_id", "lead_days"]).sort_values("lead_days")
    stations = []
    for node_id in tables.forecast_errors.node_id.unique():
        forecast = [{
            "lead_days": row.lead_days, "date": row.target_on, "gauge_on_cfs": row.gauge_on_cfs,
            "estimated_cfs": row.flow_cfs, "average_fill_cfs": row.average_fill_cfs,
            "outcome_cfs": value_on(store.measured_lookup, node_id, "inflow_cfs", row.target_on),
            "gauge_on_error_pct": row.gauge_on_error_pct, "estimated_error_pct": row.estimated_error_pct,
            "average_fill_error_pct": row.average_fill_error_pct,
        } for row in issued[issued.node_id == node_id].itertuples()]
        stations.append({"node_id": node_id, "name": names[node_id], "forecast": forecast})
    return sorted(stations, key=lambda station: station["node_id"] != gauge)


@router.get("/gauge-off", response_model=list[str])
def get_simulated_gauges(tables: GaugeOffTables | None = Depends(get_gauge_off_tables)) -> list[str]:
    """The gauges that can be switched off in a simulation. Empty until scripts.build_gauge_off has been run."""
    return tables.gauges if tables else []


@router.get("/gauge-off/{node_id}", response_model=GaugeOffReport)
def get_gauge_off_report(node_id: str, day: dt.date = Depends(replay_day), store: ReplayStore = Depends(get_store),
                         tables: GaugeOffTables | None = Depends(get_gauge_off_tables)) -> dict:
    """How the switched-off gauge is estimated on `day`, and what that does to the forecasts that read it."""
    if tables is None or node_id not in tables.gauges:
        raise HTTPException(status_code=404, detail=f"No gauge-off simulation for {node_id}")
    simulated = tables.for_gauge(node_id)
    return {"gauge_id": node_id, "estimate": estimate_on(store, simulated, node_id, day),
            "affected": affected_stations(store, simulated, node_id, day)}
