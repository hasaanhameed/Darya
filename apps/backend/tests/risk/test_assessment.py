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


def test_alert_only_when_the_forecast_peak_is_in_a_higher_category():
    rising, steady = assess(), assess(reach_id="taunsa_guddu", forecast=[point(1, 400_000)])
    alerts = alerts_from([rising, steady], {"guddu_sukkur": "Guddu", "taunsa_guddu": "Taunsa"})
    assert [a["reach_id"] for a in alerts] == ["guddu_sukkur"]
    assert alerts[0]["message"] == "Forecast to reach High at Guddu by 29 Aug."
