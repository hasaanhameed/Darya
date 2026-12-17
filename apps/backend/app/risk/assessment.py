"""Risk for a reach on one day, with plain reasons, and the alerts that follow from it (ADR-055).

A reach is judged at its upstream node: the flow it receives now, and the forecast peak over the next 3 days,
against that node's FFC flood limits. Nothing here is an official warning; the dashboard says so on every page.
"""

import datetime as dt
from dataclasses import dataclass

from app.risk.categories import CATEGORY_LABEL, category_for_flow, rank

ALERT_FROM = "low"  # alerts are shown from this flood category up (ADR-055)
CHANGE_WORTH_MENTIONING = 0.05  # a 3-day change of 5% or more is listed as a reason


@dataclass
class ForecastPoint:
    target_on: dt.date
    lead_days: int
    flow_cfs: float
    low_cfs: float
    high_cfs: float
    model: str


def format_day(day: dt.date) -> str:
    return f"{day.day} {day:%b}"


def skill_reason(node_name: str, peak: ForecastPoint, skill_by_lead: dict[int, float]) -> str:
    """How good this forecast has been, as measured on past flood seasons it was not trained on."""
    if peak.model == "persistence":
        return (f"Forecast for {node_name} is no change from the last reading: on past flood seasons the model "
                f"did not beat that here.")
    pnse = skill_by_lead.get(peak.lead_days)
    if pnse is None:
        return f"No measured skill for the forecast at {node_name}."
    verdict = "better than" if pnse > 0 else "no better than"
    return (f"On past flood seasons, the {peak.lead_days}-day forecast at {node_name} was {verdict} assuming "
            f"no change (skill {pnse:+.2f}; 0 means equal, 1 is perfect).")


def no_forecast_reason(node_name: str, skill_by_lead: dict[int, float], day: dt.date) -> str:
    """The same reasons as the station card (StationReadings.tsx)."""
    if not skill_by_lead:
        return f"No forecast for {node_name}: FFC publishes no daily flows for this site."
    if (day.month, day.day) == (10, 31):
        return f"No forecast for {node_name} on this day: forecasts only cover July to October."
    return f"No forecast for {node_name} on this day: some readings from the past week are missing."


def assess_reach(reach_id: str, node_name: str, limits: dict[str, float] | None, flow_cfs: float | None,
                 flow_3_days_ago_cfs: float | None, forecast: list[ForecastPoint], skill_by_lead: dict[int, float],
                 day: dt.date, assessed_at: dt.datetime) -> dict | None:
    """The ReachRisk for one reach, or None when it can't be assessed (no limits or no flow reading)."""
    if limits is None or flow_cfs is None:
        return None

    category = category_for_flow(flow_cfs, limits)
    reasons = []
    if flow_3_days_ago_cfs:
        change = flow_cfs / flow_3_days_ago_cfs - 1
        if abs(change) >= CHANGE_WORTH_MENTIONING:
            direction = "rose" if change > 0 else "fell"
            reasons.append(f"Flow at {node_name} {direction} {abs(change):.0%} in 3 days.")

    if forecast:
        peak = max(forecast, key=lambda point: point.flow_cfs)
        peak_category = category_for_flow(peak.flow_cfs, limits)
        peak_on, low, high = peak.target_on, peak.low_cfs, peak.high_cfs
    else:
        peak, peak_category, peak_on, low, high = None, category, day, flow_cfs, flow_cfs
        reasons.append(no_forecast_reason(node_name, skill_by_lead, day))

    if rank(peak_category) > rank(category):
        reasons.append(f"The forecast passes the {CATEGORY_LABEL[peak_category]} limit for {node_name} "
                       f"on {format_day(peak_on)}.")
    elif category != "normal":
        reasons.append(f"Flow is above the {CATEGORY_LABEL[category]} limit for {node_name}.")
    if peak is not None:
        reasons.append(skill_reason(node_name, peak, skill_by_lead))

    return {
        "reach_id": reach_id,
        "category": category,
        "peak_category": peak_category,
        "peak_on": peak_on,
        "peak_range_low": category_for_flow(low, limits),
        "peak_range_high": category_for_flow(high, limits),
        "reasons": reasons,
        "based_on": "measured",
        "assessed_at": assessed_at,
    }


def alerts_from(risks: list[dict], node_name_by_reach: dict[str, str]) -> list[dict]:
    """An alert for every reach at ALERT_FROM or above, now or at the forecast peak."""
    alerts = []
    for risk in risks:
        category = max(risk["category"], risk["peak_category"], key=rank)
        if rank(category) < rank(ALERT_FROM):
            continue
        node_name = node_name_by_reach[risk["reach_id"]]
        if rank(category) > rank(risk["category"]):
            message = (f"Forecast to reach the {CATEGORY_LABEL[category]} flood level at {node_name} "
                       f"by {format_day(risk['peak_on'])}.")
        else:
            message = f"Flow is at the {CATEGORY_LABEL[category]} flood level at {node_name}."
        alerts.append({
            "id": f"{risk['reach_id']}-{risk['assessed_at']:%Y%m%d}",
            "reach_id": risk["reach_id"],
            "category": category,
            "message": message,
            "status": "active",
            "issued_at": risk["assessed_at"],
        })
    return alerts
