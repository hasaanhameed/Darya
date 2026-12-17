"""Dependencies shared by the dashboard routes."""

import datetime as dt

from fastapi import Depends, HTTPException, Query, Request

from app.twin.gauge_off_store import GaugeOffTables
from app.twin.replay_store import ReplayStore


def get_store(request: Request,
              gauge_off: str | None = Query(None, description="Simulate this gauge being switched off (ADR-056)"),
              ) -> ReplayStore:
    """The replay window's data, loaded once at startup (app.main), with one gauge switched off if asked."""
    if gauge_off is None:
        return request.app.state.replay_store
    if gauge_off not in request.app.state.gauge_off_stores:
        raise HTTPException(status_code=404, detail=f"No gauge-off simulation for {gauge_off}")
    return request.app.state.gauge_off_stores[gauge_off]


def get_gauge_off_tables(request: Request) -> GaugeOffTables | None:
    return request.app.state.gauge_off_tables


def replay_day(day: dt.date | None = Query(None, description="Day to show (YYYY-MM-DD); the last day by default"),
               store: ReplayStore = Depends(get_store)) -> dt.date:
    """The asked day, which must lie inside the replay window (ADR-054). Defaults to the window's last day."""
    if day is None:
        return store.last_day
    if not store.first_day <= day <= store.last_day:
        raise HTTPException(status_code=422, detail=f"day must be between {store.first_day} and {store.last_day}")
    return day
