"""W3: do satellite rain totals over the catchment make flow alerts earlier or better?

W1's forecaster sees only flows. A rising river is often preceded by rain upstream, which Darya already ingests
(IMERG Late catchment rainfall per node, published the next day at about 14:00 UTC, so a forecast issued after that
time can use rain up to the end of day t, the same day as the latest WAPDA flow). Here the W1 forecaster is fitted
again with two extra inputs (catchment rain on day t, and its 3-day total, both as log1p) and compared with W1 on the
same days: Brier skill, economic value, and the hysteresis alert rule (events warned, lead time, false alarms).
Run from this folder: python w3_rain_informed_alerts.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

from w1_alert_rules import (LEADS, LIMITS_CFS, OBSERVATIONS, alert_states, design, economic_value,
                            exceed_probability, forecast_site, load_flows, score_rule)

RESULTS = Path(__file__).parent / "results" / "w3"


def load_catchment_rain(days):
    obs = pd.read_csv(OBSERVATIONS, usecols=["date", "node_id", "variable", "value"], parse_dates=["date"])
    rain = obs[obs.variable == "catchment_rainfall_mm"].pivot(index="date", columns="node_id", values="value")
    return rain.reindex(days)


def make_rain_design(rain):
    def design_with_rain(flows, site, lead):
        x, target = design(flows, site, lead)
        x["rain_today"] = np.log1p(rain[site])
        x["rain_3day"] = np.log1p(rain[site].rolling(3).sum())
        return x, target
    return design_with_rain


def evaluate(flows, site, limit, make):
    per_lead = {lead: forecast_site(flows, site, lead, make) for lead in LEADS}
    out = {}
    for lead, rows in per_lead.items():
        valid = pd.DatetimeIndex([r["valid"] for r in rows])
        obs = flows[site].reindex(valid).to_numpy()
        keep = ~np.isnan(obs)
        prob, event = exceed_probability(rows, limit)[keep], obs[keep] >= limit
        out[lead] = pd.DataFrame({"valid": valid[keep], "prob": prob, "event": event})
    issued = pd.DatetimeIndex(sorted({r["issued"] for r in per_lead[1]}))
    prob_by_lead = np.column_stack([
        pd.Series(exceed_probability(per_lead[lead], limit),
                  index=pd.DatetimeIndex([r["issued"] for r in per_lead[lead]])).reindex(issued).to_numpy()
        for lead in LEADS])
    return out, issued, prob_by_lead


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    flows = load_flows()
    rain = load_catchment_rain(flows.index)
    variants = {"flow_only": design, "flow_plus_rain": make_rain_design(rain)}
    prob_rows, rule_rows = [], []
    for site, (low, _) in LIMITS_CFS.items():
        results = {name: evaluate(flows, site, low, make) for name, make in variants.items()}
        # score only issue/valid days both variants have, so the comparison is like for like
        for lead in LEADS:
            a, b = results["flow_only"][0][lead], results["flow_plus_rain"][0][lead]
            both = a.merge(b, on=["valid", "event"], suffixes=("_flow", "_rain"))
            for name in variants:
                p, e = both[f"prob_{'flow' if name == 'flow_only' else 'rain'}"].to_numpy(), both.event.to_numpy()
                prob_rows.append({"site": site, "lead": lead, "variant": name, "n": len(e), "events": int(e.sum()),
                                  "brier": np.mean((p - e) ** 2), "base_rate": e.mean(),
                                  "value_cost_loss_0.1": max(economic_value(p > q, e, 0.1) for q in np.arange(.05, 1, .05)),
                                  "value_cost_loss_0.3": max(economic_value(p > q, e, 0.3) for q in np.arange(.05, 1, .05))})
        issued_both = results["flow_only"][1].intersection(results["flow_plus_rain"][1])
        obs_issue = flows[site].reindex(issued_both).to_numpy() >= low
        next_obs = np.column_stack([flows[site].reindex(issued_both + pd.Timedelta(days=k)).to_numpy() >= low
                                    for k in LEADS]).any(axis=1)
        for name, (_, issued, prob_by_lead) in results.items():
            pbl = pd.DataFrame(prob_by_lead, index=issued).reindex(issued_both).to_numpy()
            for p in [0.1, 0.2, 0.3]:
                rule_rows.append({"site": site, "variant": name, "p": p,
                                  **score_rule(alert_states(pbl, "hysteresis", p), obs_issue, next_obs)})
    probs, rules = pd.DataFrame(prob_rows), pd.DataFrame(rule_rows)
    probs.to_csv(RESULTS / "probability_by_site.csv", index=False)
    rules.to_csv(RESULTS / "hysteresis_alerts_by_site.csv", index=False)
    pooled = probs.groupby(["lead", "variant"]).apply(lambda g: pd.Series({
        "events": g.events.sum(),
        "brier_skill": 1 - (g.brier * g.n).sum() / (g.base_rate * (1 - g.base_rate) * g.n).sum(),
        "value_cost_loss_0.1": g["value_cost_loss_0.1"].mean(),
        "value_cost_loss_0.3": g["value_cost_loss_0.3"].mean()}))
    pooled_rules = rules.groupby(["variant", "p"])[["events", "events_warned", "alert_episodes", "false_episodes",
                                                     "switches", "alert_days"]].sum()
    pooled_rules["mean_lead_days"] = rules.groupby(["variant", "p"]).apply(
        lambda g: np.average(g.mean_lead_days, weights=g.events))
    pooled.to_csv(RESULTS / "probability_pooled.csv")
    pooled_rules.to_csv(RESULTS / "hysteresis_alerts_pooled.csv")
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(pooled)
        print(pooled_rules)


if __name__ == "__main__":
    main()
