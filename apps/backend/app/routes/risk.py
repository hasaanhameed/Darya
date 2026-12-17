import datetime as dt
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.risk.assessment import ForecastPoint, alerts_from, assess_reach
from app.routes.dependencies import get_store, replay_day
from app.routes.schemas import Alert, ReachRisk
from app.twin.node_readings import latest_value, value_on
from app.twin.replay_clock import issue_day, issue_time
from app.twin.replay_store import ReplayStore

router = APIRouter(tags=["risk"])


def limits_cfs(flood_limits_kcfs: dict | None) -> dict | None:
    """The network's limits (thousands of cusecs, as the dashboard shows them) in cusecs, keyed low_cfs ..."""
    if flood_limits_kcfs is None:
        return None
    return {key.replace("_kcfs", "_cfs"): (None if value is None else value * 1000)
            for key, value in flood_limits_kcfs.items()}


def assess_day(store: ReplayStore, day: dt.date) -> list[dict]:
    """Risk for every reach that can be assessed on `day`, judged at the reach's upstream node."""
    names = {node["id"]: node["name"] for node in store.network["nodes"]}
    limits = {node["id"]: limits_cfs(node["flood_limits"]) for node in store.network["nodes"]}
    forecasts = store.forecasts[store.forecasts.issued_on == issue_day(day)]
    risks = []
    for reach in store.network["reaches"]:
        node_id = reach["from_node_id"]
        flow = latest_value(store.reading_lookup, node_id, "inflow_cfs", day)
        node_forecasts = forecasts[forecasts.node_id == node_id]
        node_skill = store.skill[store.skill.node_id == node_id]
        risk = assess_reach(
            reach_id=reach["id"],
            node_name=names[node_id],
            limits=limits[node_id],
            flow_cfs=flow["value"] if flow else None,
            flow_3_days_ago_cfs=value_on(store.reading_lookup, node_id, "inflow_cfs", day - dt.timedelta(days=3)),
            forecast=[ForecastPoint(row.target_on, row.lead_days, row.flow_cfs, row.low_cfs, row.high_cfs, row.model)
                      for row in node_forecasts.itertuples()],
            skill_by_lead=dict(zip(node_skill.lead_days, node_skill.served_pnse)),
            day=day,
            assessed_at=issue_time(day),
        )
        if risk is not None:
            risk["based_on"] = flow["kind"]
            risks.append(risk)
    return risks


@router.get("/risk", response_model=list[ReachRisk])
def get_risk(day: dt.date = Depends(replay_day), store: ReplayStore = Depends(get_store)) -> list[dict]:
    """Flood category per reach now and at the forecast peak, with reasons. Reaches that can't be assessed are left out."""
    return assess_day(store, day)


@router.get("/alerts", response_model=list[Alert])
def get_alerts(status: Literal["active", "closed"] = Query("active"), day: dt.date = Depends(replay_day),
               store: ReplayStore = Depends(get_store)) -> list[dict]:
    """Reaches at the Low flood level or above, now or at the forecast peak. Not an official warning."""
    if status == "closed":
        return []  # alerts are worked out per day and not stored, so there is no history of closed ones yet
    names = {node["id"]: node["name"] for node in store.network["nodes"]}
    node_name_by_reach = {reach["id"]: names[reach["from_node_id"]] for reach in store.network["reaches"]}
    return alerts_from(assess_day(store, day), node_name_by_reach)
