"""Response shapes of the dashboard API. They match apps/frontend/src/lib/api/types.ts field for field.

Units are part of every field name. Dates are calendar days; timestamps are UTC.
"""

import datetime as dt
from typing import Literal

from pydantic import BaseModel

RiskCategory = Literal["normal", "low", "medium", "high", "very_high", "exceptional"]
NodeType = Literal["dam", "barrage", "headworks", "gauge", "confluence"]
ReadingKind = Literal["measured", "modelled", "estimated"]  # estimated: Darya's stand-in for a switched-off gauge


class FloodLimits(BaseModel):
    """FFC discharge limits in thousands of cusecs. Some sites have no Exceptional limit."""

    low_kcfs: float
    medium_kcfs: float
    high_kcfs: float
    very_high_kcfs: float
    exceptional_kcfs: float | None


class RiverNode(BaseModel):
    id: str
    name: str
    river: str
    type: NodeType
    lat: float
    lon: float
    flood_limits: FloodLimits | None
    flow_note: str | None


class Reach(BaseModel):
    id: str
    river: str
    from_node_id: str
    to_node_id: str
    path: list[tuple[float, float]]  # [longitude, latitude] points, upstream to downstream


class RiverNetwork(BaseModel):
    nodes: list[RiverNode]
    reaches: list[Reach]


class Timeline(BaseModel):
    first_day: dt.date
    last_day: dt.date


class Reading(BaseModel):
    value: float
    observed_at: str  # a date for daily reports
    source: str
    kind: ReadingKind


class NodeState(BaseModel):
    node_id: str
    inflow_cfs: Reading | None
    outflow_cfs: Reading | None
    level_ft: Reading | None


class ReachRisk(BaseModel):
    reach_id: str
    category: RiskCategory
    peak_category: RiskCategory
    peak_on: dt.date
    peak_range_low: RiskCategory
    peak_range_high: RiskCategory
    reasons: list[str]
    based_on: ReadingKind
    assessed_at: dt.datetime


class DailyFlow(BaseModel):
    date: dt.date
    flow_cfs: float


class ForecastPoint(BaseModel):
    date: dt.date
    flow_cfs: float
    low_cfs: float  # 80% range
    high_cfs: float


class DailyRain(BaseModel):
    date: dt.date
    rainfall_mm: float


class ForecastSkill(BaseModel):
    """How the served forecast scored at one lead on the flood seasons it was not trained on (ADR-053)."""

    lead_days: int
    pnse: float  # 1 - SSE(forecast) / SSE(persistence): 0 = as good as "no change", 1 = perfect
    seasons: int
    days: int
    range_coverage: float  # share of days whose outcome fell inside the 80% range
    flood_range_coverage: float | None  # the same, on days at or above the site's Low limit


class NodeSeries(BaseModel):
    node_id: str
    observed: list[DailyFlow]
    forecast: list[ForecastPoint]
    outcome: list[DailyFlow]
    kind: ReadingKind
    model: str
    issued_at: dt.datetime
    rainfall: list[DailyRain]
    rainfall_source: str
    skill: list[ForecastSkill]


class ReachWater(BaseModel):
    reach_id: str
    acquired_at: dt.datetime
    flood_area_km2: float
    normal_water_km2: float
    covered_fraction: float
    source: str


class Alert(BaseModel):
    id: str
    reach_id: str
    category: RiskCategory
    message: str
    status: Literal["active", "closed"]
    issued_at: dt.datetime


class NeighbourReading(BaseModel):
    """A gauge next to the switched-off one, which the estimate can still read."""

    node_id: str
    name: str
    position: Literal["upstream", "downstream"]
    inflow_cfs: float | None


class GaugeEstimate(BaseModel):
    """What Darya puts in place of the switched-off gauge, next to the real reading it was not shown."""

    flow_cfs: float
    low_cfs: float  # 80% range
    high_cfs: float
    measured_cfs: float | None
    typical_error_pct: float  # median over past flood seasons the estimate was not trained on
    high_flow_bias_pct: float  # how far off it is on the highest 10% of days; below 0 is too low
    seasons: int
    gauges_used: int
    neighbours: list[NeighbourReading]


class AffectedForecast(BaseModel):
    """One forecast day at a station that reads the switched-off gauge, under the three situations."""

    lead_days: int
    date: dt.date
    gauge_on_cfs: float
    estimated_cfs: float
    average_fill_cfs: float  # the gauge replaced by its long-term average, as a model without a fallback would do
    outcome_cfs: float | None
    gauge_on_error_pct: float  # typical errors over past flood seasons
    estimated_error_pct: float
    average_fill_error_pct: float


class AffectedStation(BaseModel):
    node_id: str
    name: str
    forecast: list[AffectedForecast]


class GaugeOffReport(BaseModel):
    """What switching one gauge off does on one day (ADR-056)."""

    gauge_id: str
    estimate: GaugeEstimate | None
    affected: list[AffectedStation]  # the gauge itself first, then the stations directly below it
