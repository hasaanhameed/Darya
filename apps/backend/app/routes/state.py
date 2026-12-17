import datetime as dt

from fastapi import APIRouter, Depends

from app.routes.dependencies import get_store, replay_day
from app.routes.schemas import NodeState
from app.twin.node_readings import latest_value
from app.twin.replay_store import ReplayStore

router = APIRouter(tags=["twin"])


@router.get("/state", response_model=list[NodeState])
def get_state(day: dt.date = Depends(replay_day), store: ReplayStore = Depends(get_store)) -> list[dict]:
    """The newest measured inflow, outflow and level at every node on `day` (at most 2 days old)."""
    return [{
        "node_id": node["id"],
        "inflow_cfs": latest_value(store.reading_lookup, node["id"], "inflow_cfs", day),
        "outflow_cfs": latest_value(store.reading_lookup, node["id"], "outflow_cfs", day),
        "level_ft": latest_value(store.reading_lookup, node["id"], "level_ft", day),
    } for node in store.network["nodes"]]
