import datetime as dt

from app.risk.assessment import ForecastPoint, alerts_from, assess_reach

LIMITS = {"low_cfs": 200_000, "medium_cfs": 350_000, "high_cfs": 500_000, "very_high_cfs": 700_000,
          "exceptional_cfs": 900_000}
DAY = dt.date(2022, 8, 27)
ISSUED = dt.datetime(2022, 8, 28, 3, tzinfo=dt.UTC)


def point(lead, flow, model="graph_ridge"):
    return ForecastPoint(DAY + dt.timedelta(days=lead), lead, flow, flow * 0.9, flow * 1.1, model)


def assess(**overrides):
    arguments = dict(reach_id="guddu_sukkur", node_name="Guddu", limits=LIMITS, flow_cfs=400_000,
                     flow_3_days_ago_cfs=300_000, forecast=[point(1, 450_000), point(2, 520_000), point(3, 480_000)],
                     skill_by_lead={1: 0.28, 2: 0.47, 3: 0.50}, day=DAY, assessed_at=ISSUED)
    return assess_reach(**{**arguments, **overrides})


def test_reach_without_limits_is_not_assessed():
    assert assess(limits=None) is None


def test_reach_without_a_flow_reading_is_not_assessed():
    assert assess(flow_cfs=None) is None


def test_peak_is_the_highest_forecast_day():
    risk = assess()
    assert (risk["category"], risk["peak_category"], risk["peak_on"]) == ("medium", "high", dt.date(2022, 8, 29))


def test_reasons_give_the_change_the_limit_passed_and_the_measured_skill():
    reasons = assess()["reasons"]
    assert reasons[0] == "Flow at Guddu rose 33% in 3 days."
    assert "passes the High limit for Guddu on 29 Aug" in reasons[1]
    assert "skill +0.47" in reasons[2]


def test_persistence_forecast_says_the_model_did_not_beat_no_change():
    risk = assess(forecast=[point(lead, 400_000, "persistence") for lead in (1, 2, 3)])
    assert "did not beat" in risk["reasons"][-1]


def test_node_without_forecast_keeps_todays_category_as_peak():
    risk = assess(forecast=[])
    assert risk["peak_category"] == risk["category"] == "medium"


def alerts_for(risk):
    return [(a["category"], a["message"]) for a in alerts_from([risk], {"guddu_sukkur": "Guddu"})]


def test_alert_when_the_forecast_reaches_a_higher_category():
    assert alerts_for(assess()) == [("high", "Forecast to reach the High flood level at Guddu by 29 Aug.")]


def test_alert_when_the_flow_is_already_medium_even_if_it_is_forecast_to_fall():
    falling = assess(flow_cfs=400_000, forecast=[point(1, 300_000)])
    assert alerts_for(falling) == [("medium", "Flow is at the Medium flood level at Guddu.")]


def test_alert_starts_at_the_low_limit():
    assert alerts_for(assess(flow_cfs=200_000, forecast=[])) == [("low", "Flow is at the Low flood level at Guddu.")]
    assert alerts_for(assess(flow_cfs=199_000, forecast=[])) == []


def test_missing_forecast_gives_the_real_reason():
    assert "past week are missing" in assess(forecast=[])["reasons"][1]
    assert "FFC publishes no daily flows" in assess(forecast=[], skill_by_lead={})["reasons"][1]
    assert "only cover July to October" in assess(forecast=[], day=dt.date(2022, 10, 31))["reasons"][1]
