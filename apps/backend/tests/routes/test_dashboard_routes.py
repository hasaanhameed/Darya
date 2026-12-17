"""API tests against a small in-memory replay store (no database)."""

import datetime as dt

import pandas as pd
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.routes.dependencies import get_store
from app.twin.replay_store import ReplayStore

FIRST, LAST = dt.date(2022, 8, 1), dt.date(2022, 8, 5)
DAYS = [FIRST + dt.timedelta(days=i) for i in range(-3, 9)]


def fake_store() -> ReplayStore:
    nodes = [
        {"id": "guddu", "name": "Guddu", "river": "Indus", "type": "barrage", "lat": 28.42, "lon": 69.71,
         "flood_limits": {"low_kcfs": 200, "medium_kcfs": 350, "high_kcfs": 500, "very_high_kcfs": 700,
                          "exceptional_kcfs": 900}, "flow_note": None},
        {"id": "sukkur", "name": "Sukkur", "river": "Indus", "type": "barrage", "lat": 27.68, "lon": 68.85,
         "flood_limits": None, "flow_note": None},
    ]
    reaches = [{"id": "guddu_sukkur", "river": "Indus", "from_node_id": "guddu", "to_node_id": "sukkur",
                "path": [[69.71, 28.42], [68.85, 27.68]]}]
    readings = pd.DataFrame({"node_id": "guddu", "observed_on": DAYS, "inflow_cfs": [250_000.0 + 10_000 * i for i in
                             range(len(DAYS))], "outflow_cfs": None, "level_ft": None,
                             "source": "FFC annual flood report"})
    forecasts = pd.DataFrame([{"node_id": "guddu", "issued_on": day + dt.timedelta(days=1), "lead_days": lead,
                               "target_on": day + dt.timedelta(days=lead), "model": "graph_ridge",
                               "flow_cfs": 340_000.0 + 10_000 * lead, "low_cfs": 320_000.0, "high_cfs": 380_000.0}
                              for day in DAYS for lead in (1, 2, 3)])
    skill = pd.DataFrame({"node_id": "guddu", "lead_days": [1, 2, 3], "served_pnse": [0.28, 0.47, 0.50],
                          "seasons": 9, "days": 1000, "range_coverage": 0.8, "flood_range_coverage": [0.7, None, 0.6]})
    rain = pd.DataFrame({"node_id": "guddu", "observed_on": DAYS, "rainfall_mm": 1.5})
    passes = pd.DataFrame({"reach_id": "guddu_sukkur",
                           "acquired_at": [pd.Timestamp("2022-07-30T01:00Z"), pd.Timestamp("2022-08-04T01:00Z")],
                           "flood_area_km2": [10.0, 50.0], "normal_water_km2": 20.0, "covered_fraction": 0.9})
    return ReplayStore(FIRST, LAST, {"nodes": nodes, "reaches": reaches}, readings, readings, forecasts, skill, rain, passes)


@pytest.fixture
async def client():
    app.dependency_overrides[get_store] = fake_store
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_timeline_is_the_replay_window(client):
    assert (await client.get("/timeline")).json() == {"first_day": "2022-08-01", "last_day": "2022-08-05"}


@pytest.mark.anyio
async def test_day_outside_the_window_is_rejected(client):
    assert (await client.get("/state", params={"day": "2022-09-01"})).status_code == 422


@pytest.mark.anyio
async def test_state_gives_the_days_reading_and_nothing_for_an_unreported_node(client):
    state = {s["node_id"]: s for s in (await client.get("/state", params={"day": "2022-08-03"})).json()}
    assert state["guddu"]["inflow_cfs"]["observed_at"] == "2022-08-03"
    assert state["sukkur"]["inflow_cfs"] is None


@pytest.mark.anyio
async def test_series_uses_the_forecast_issued_the_next_morning_and_its_measured_skill(client):
    series = (await client.get("/nodes/guddu/series", params={"day": "2022-08-03"})).json()
    assert [f["date"] for f in series["forecast"]] == ["2022-08-04", "2022-08-05", "2022-08-06"]
    assert series["issued_at"] == "2022-08-04T03:00:00Z"
    assert series["observed"][-1]["date"] == "2022-08-03"
    assert series["rainfall"][-1]["date"] == "2022-08-02"  # rain for the day itself is not in yet
    assert [s["pnse"] for s in series["skill"]] == [0.28, 0.47, 0.50]
    assert series["skill"][1]["flood_range_coverage"] is None


@pytest.mark.anyio
async def test_risk_and_alert_when_the_forecast_crosses_a_limit(client):
    risk = (await client.get("/risk", params={"day": "2022-08-03"})).json()
    assert [(r["reach_id"], r["category"], r["peak_category"]) for r in risk] == [("guddu_sukkur", "low", "medium")]
    alerts = (await client.get("/alerts", params={"status": "active", "day": "2022-08-03"})).json()
    assert alerts[0]["message"] == "Forecast to reach the Medium flood level at Guddu by 6 Aug."


@pytest.mark.anyio
async def test_water_shows_only_passes_older_than_72_hours(client):
    water = (await client.get("/water", params={"day": "2022-08-03"})).json()
    assert [w["acquired_at"] for w in water] == ["2022-07-30T01:00:00Z"]


@pytest.mark.anyio
async def test_unknown_node_is_not_found(client):
    assert (await client.get("/nodes/nowhere/series")).status_code == 404
