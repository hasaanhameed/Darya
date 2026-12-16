from fastapi import APIRouter, Depends

from app.routes.dependencies import get_store
from app.routes.schemas import RiverNetwork, Timeline
from app.twin.replay_store import ReplayStore

router = APIRouter(tags=["network"])


@router.get("/timeline", response_model=Timeline)
def get_timeline(store: ReplayStore = Depends(get_store)) -> dict:
    """The first and last day the dashboard can show (the replay window, ADR-054)."""
    return {"first_day": store.first_day, "last_day": store.last_day}


@router.get("/network", response_model=RiverNetwork)
def get_network(store: ReplayStore = Depends(get_store)) -> dict:
    """Nodes with their FFC flood limits, and reaches with their river course."""
    return store.network
