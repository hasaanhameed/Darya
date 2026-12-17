"""The Darya dashboard API. Run from apps/backend: uvicorn app.main:app --reload (docs at /docs)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from app.core.config import settings
from app.core.database import SessionLocal
from app.routes import gauge_off, network, risk, series, state, water
from app.twin.gauge_off_store import read_gauge_off_tables, switch_off
from app.twin.replay_store import load_replay_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Read the replay window's data once, before the first request (ADR-054)."""
    async with SessionLocal() as session:
        app.state.replay_store = await load_replay_store(session, settings.replay_first_day, settings.replay_last_day)
    tables = read_gauge_off_tables(settings.gauge_off_dir)
    app.state.gauge_off_tables = tables
    app.state.gauge_off_stores = {gauge: switch_off(app.state.replay_store, tables, gauge)
                                  for gauge in (tables.gauges if tables else [])}
    yield


def operation_id(route: APIRoute) -> str:
    """Clean operation ids (the function names), for the frontend's generated client."""
    return route.name


app = FastAPI(
    title="Darya API",
    description="Digital twin of the Indus river system: a research prototype, not an official flood warning service.",
    lifespan=lifespan,
    generate_unique_id_function=operation_id,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET"], allow_headers=["*"])

for module in (network, state, series, risk, water, gauge_off):
    app.include_router(module.router)
