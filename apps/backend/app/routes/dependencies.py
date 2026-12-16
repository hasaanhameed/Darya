"""Dependencies shared by the dashboard routes."""

import datetime as dt

from fastapi import Depends, HTTPException, Query, Request

from app.twin.replay_store import ReplayStore


def get_store(request: Request) -> ReplayStore:
    """The replay window's data, loaded once at startup (app.main)."""
    return request.app.state.replay_store


def replay_day(day: dt.date | None = Query(None, description="Day to show (YYYY-MM-DD); the last day by default"),
               store: ReplayStore = Depends(get_store)) -> dt.date:
    """The asked day, which must lie inside the replay window (ADR-054). Defaults to the window's last day."""
    if day is None:
        return store.last_day
    if not store.first_day <= day <= store.last_day:
        raise HTTPException(status_code=422, detail=f"day must be between {store.first_day} and {store.last_day}")
    return day
