import datetime as dt

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from app.routes.dependencies import get_store, replay_day
from app.routes.schemas import ReachWater
from app.twin.replay_clock import last_usable_pass_time
from app.twin.replay_store import ReplayStore

router = APIRouter(tags=["satellite"])

SOURCE = "Sentinel-1 radar"


def usable_passes(store: ReplayStore, day: dt.date) -> pd.DataFrame:
    """Passes from this season that are usable on `day` (taken at least 72 h before the issue time), oldest first."""
    return store.passes[store.passes.acquired_at <= last_usable_pass_time(day)]


def to_response(passes: pd.DataFrame) -> list[dict]:
    return passes.assign(source=SOURCE).to_dict("records")


@router.get("/water", response_model=list[ReachWater])
def get_water(day: dt.date = Depends(replay_day), store: ReplayStore = Depends(get_store)) -> list[dict]:
    """The newest usable satellite pass per reach on `day`."""
    return to_response(usable_passes(store, day).groupby("reach_id").tail(1))


@router.get("/reaches/{reach_id}/water", response_model=list[ReachWater])
def get_reach_water(reach_id: str, day: dt.date = Depends(replay_day),
                    store: ReplayStore = Depends(get_store)) -> list[dict]:
    """Every usable satellite pass over one reach this season up to `day`, oldest first."""
    if reach_id not in {reach["id"] for reach in store.network["reaches"]}:
        raise HTTPException(status_code=404, detail=f"No reach {reach_id}")
    passes = usable_passes(store, day)
    return to_response(passes[passes.reach_id == reach_id])
