import datetime as dt

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from app.forecast.forecast_reader import MODEL_DESCRIPTIONS
from app.routes.dependencies import get_store, replay_day
from app.routes.schemas import NodeSeries
from app.twin.node_readings import reading_kind
from app.twin.replay_clock import issue_day, issue_time, last_rain_day
from app.twin.replay_store import ReplayStore

router = APIRouter(tags=["forecasts"])

PAST_DAYS = 14
RAINFALL_SOURCE = "GPM IMERG Late (satellite)"


def describe_models(models_by_lead: dict[int, str]) -> str:
    """One line naming the model behind the forecast, per lead where they differ."""
    if not models_by_lead:
        return "No forecast: FFC publishes no daily flows here"
    names = set(models_by_lead.values())
    if len(names) == 1:
        return MODEL_DESCRIPTIONS[names.pop()]
    return "; ".join(f"day {lead}: {MODEL_DESCRIPTIONS[model]}" for lead, model in sorted(models_by_lead.items()))


def records_without_nan(frame: pd.DataFrame) -> list[dict]:
    return frame.astype(object).where(frame.notna(), None).to_dict("records")  # NaN → null


@router.get("/nodes/{node_id}/series", response_model=NodeSeries)
def get_node_series(node_id: str, day: dt.date = Depends(replay_day), store: ReplayStore = Depends(get_store)) -> dict:
    """Two weeks of measured inflow up to `day`, the 3-day forecast issued the next morning, what then happened,
    local rain known by then, and how the forecast has scored on past flood seasons."""
    if node_id not in {node["id"] for node in store.network["nodes"]}:
        raise HTTPException(status_code=404, detail=f"No node {node_id}")
    first = day - dt.timedelta(days=PAST_DAYS - 1)
    readings = store.readings
    flows = readings[(readings.node_id == node_id) & readings.inflow_cfs.notna()]
    forecasts = store.forecasts[(store.forecasts.node_id == node_id) & (store.forecasts.issued_on == issue_day(day))]
    rain = store.rain[(store.rain.node_id == node_id) & store.rain.observed_on.between(first, last_rain_day(day))]
    skill = store.skill[store.skill.node_id == node_id]

    observed = flows[flows.observed_on.between(first, day)]
    measured = store.measured[(store.measured.node_id == node_id) & store.measured.inflow_cfs.notna()]
    outcome = measured[measured.observed_on.isin(set(forecasts.target_on))]
    return {
        "node_id": node_id,
        "observed": [{"date": d, "flow_cfs": v} for d, v in zip(observed.observed_on, observed.inflow_cfs)],
        "forecast": forecasts.rename(columns={"target_on": "date"})[["date", "flow_cfs", "low_cfs", "high_cfs"]]
                    .to_dict("records"),
        "outcome": [{"date": d, "flow_cfs": v} for d, v in zip(outcome.observed_on, outcome.inflow_cfs)],
        "kind": reading_kind(flows.source.iloc[-1]) if not flows.empty else "measured",
        "model": describe_models(dict(zip(forecasts.lead_days, forecasts.model))),
        "issued_at": issue_time(day),
        "rainfall": rain.rename(columns={"observed_on": "date"})[["date", "rainfall_mm"]].to_dict("records"),
        "rainfall_source": RAINFALL_SOURCE,
        "skill": records_without_nan(skill.rename(columns={"served_pnse": "pnse"}).drop(columns="node_id")),
    }
