"""W1: turning flow forecasts into alerts (the decision layer of a warning system).

Darya already forecasts flow and flood-category probabilities (E6, N6 on the experiments branch). This asks the next
question: given those forecasts, WHEN should the dashboard raise an alert? Tested on WAPDA's observed daily inflow,
July 2022 to October 2026, at the five WAPDA sites that have FFD flood limits (Low and Medium, in cusecs):
Tarbela, Jinnah (Kalabagh), Chashma 250k/375k; Warsak 40k/60k; Mangla 75k/110k.

1. A simple, transparent forecaster per site and lead time (1-3 days): least squares on log flow using today's flow,
   its 1-day change, upstream flows today (for Jinnah and Chashma) and the season. Fitted leave-one-year-out (the
   year being scored is never used to fit). The probability of crossing a limit is the share of training residuals
   that would put the forecast above it (an empirical, not Gaussian, spread).
2. Probability vs yes/no: the relative economic value (Richardson 2000) of acting on "probability > p" against
   acting on the single best guess, for users with different cost/loss ratios.
3. Alert rules, judged per flood event (a run of days above the limit): a single forecast above p; EFAS-style
   persistence (above p on two issue days in a row); hysteresis (switch on at p, off only below p/2). Scored by events
   warned ahead of time, warning lead time, false alarms, and how often the alert flips on and off.

Wording note: these are decision-support alerts for analysts, not official flood warnings (see CLAUDE.md).
Run from this folder: python w1_alert_rules.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

OBSERVATIONS = Path("C:/Darya/data/derived/forecast_dataset/observations_9b70d2cb1f16.csv")
RESULTS = Path(__file__).parent / "results" / "w1"
LIMITS_CFS = {"tarbela": (250e3, 375e3), "jinnah": (250e3, 375e3), "chashma": (250e3, 375e3),
              "warsak": (40e3, 60e3), "mangla": (75e3, 110e3)}
UPSTREAM = {"jinnah": ["tarbela_out", "warsak"], "chashma": ["jinnah", "tarbela_out", "warsak"]}
LEADS = [1, 2, 3]
COST_LOSS = np.round(np.arange(0.02, 1.0, 0.02), 2)
PROB_GRID = np.round(np.arange(0.05, 1.0, 0.05), 2)


def load_flows():
    obs = pd.read_csv(OBSERVATIONS, usecols=["date", "node_id", "variable", "value"], parse_dates=["date"])
    obs = obs[obs.variable.isin(["inflow_cfs", "outflow_cfs"])]
    inflow = obs[obs.variable == "inflow_cfs"].pivot(index="date", columns="node_id", values="value")
    inflow["tarbela_out"] = obs[(obs.variable == "outflow_cfs") & (obs.node_id == "tarbela")].set_index("date")["value"]
    days = pd.date_range(inflow.index.min(), inflow.index.max(), freq="D")
    return inflow.reindex(days)


def design(flows, site, lead):
    """Features known at the end of day t, and the target log flow on day t + lead."""
    logq = np.log(flows.clip(lower=1))
    doy = 2 * np.pi * flows.index.dayofyear / 365.25
    x = pd.DataFrame({"logq": logq[site], "change": logq[site] - logq[site].shift(1),
                      "sin": np.sin(doy), "cos": np.cos(doy)}, index=flows.index)
    for up in UPSTREAM.get(site, []):
        x[f"up_{up}"] = logq[up]
    target = logq[site].shift(-lead)
    return x, target


def forecast_site(flows, site, lead, make_design=design):
    """Leave-one-year-out forecasts: median log flow and the training residuals to spread it."""
    x, target = make_design(flows, site, lead)
    ok = x.notna().all(axis=1) & target.notna()
    years = x.index.year
    rows = []
    for year in np.unique(years[ok]):
        train, test = ok & (years != year), ok & (years == year)
        a = np.column_stack([np.ones(train.sum()), x[train].to_numpy()])
        coef, *_ = np.linalg.lstsq(a, target[train].to_numpy(), rcond=None)
        resid = target[train].to_numpy() - a @ coef
        monsoon_train = x.index[train].month.isin([6, 7, 8, 9])
        mu = np.column_stack([np.ones(test.sum()), x[test].to_numpy()]) @ coef
        for day, m in zip(x.index[test], mu):
            spread = resid[monsoon_train] if day.month in (6, 7, 8, 9) else resid[~monsoon_train]
            rows.append({"issued": day, "valid": day + pd.Timedelta(days=lead), "lead": lead, "mu": m,
                         "spread": spread})
    return rows


def exceed_probability(rows, limit_cfs):
    log_limit = np.log(limit_cfs)
    return np.array([np.mean(r["mu"] + r["spread"] > log_limit) for r in rows])


def economic_value(alert, event, cost_loss):
    """Relative economic value (Richardson 2000): 1 = perfect, 0 = no better than always/never acting."""
    s = event.mean()
    hits, false_alarms, misses = (alert & event).mean(), (alert & ~event).mean(), (~alert & event).mean()
    expense = cost_loss * (hits + false_alarms) + misses
    climate = min(cost_loss, s)
    perfect = cost_loss * s
    return (climate - expense) / (climate - perfect) if climate > perfect else np.nan


def onsets(event):
    """Start positions of runs of event days that follow at least 3 dry days."""
    starts = []
    for i in range(len(event)):
        if event[i] and not event[max(0, i - 3):i].any():
            starts.append(i)
    return starts


def alert_states(prob_by_lead, rule, p):
    """Alert on/off per issue day from the highest probability across lead times."""
    top = np.nanmax(prob_by_lead, axis=1)
    above = top > p
    if rule == "single":
        return above
    if rule == "persistence":
        return above & np.concatenate([[False], above[:-1]])
    state, out = False, np.zeros(len(top), bool)
    for i, value in enumerate(top):
        state = value > p if not state else value > p / 2
        out[i] = state
    return out


def score_rule(state, event_on_issue_day, event_next):
    """Event-based scores. event_next[i]: is there an event day in the 1-3 days after issue day i."""
    starts = onsets(event_on_issue_day)
    warned, leads = 0, []
    for s in starts:
        lead = 0
        for k in (1, 2, 3):
            if s - k >= 0 and state[s - k]:
                lead = k
            else:
                break
        warned += lead > 0
        leads.append(lead)
    episodes, false_episodes, i = 0, 0, 0
    while i < len(state):
        if state[i]:
            j = i
            while j < len(state) and state[j]:
                j += 1
            episodes += 1
            if not (event_on_issue_day[i:j].any() or event_next[i:j].any()):
                false_episodes += 1
            i = j
        else:
            i += 1
    flips = int(np.sum(state[1:] != state[:-1]))
    return {"events": len(starts), "events_warned": warned, "mean_lead_days": np.mean(leads) if leads else np.nan,
            "alert_episodes": episodes, "false_episodes": false_episodes, "switches": flips,
            "alert_days": int(state.sum())}


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    flows = load_flows()
    value_rows, rule_rows, prob_rows = [], [], []
    for site, limits in LIMITS_CFS.items():
        per_lead = {lead: forecast_site(flows, site, lead) for lead in LEADS}
        for level, limit in zip(["low", "medium"], limits):
            for lead, rows in per_lead.items():
                valid = pd.DatetimeIndex([r["valid"] for r in rows])
                obs = flows[site].reindex(valid).to_numpy()
                keep = ~np.isnan(obs)
                prob = exceed_probability(rows, limit)[keep]
                median_alert = (np.array([r["mu"] for r in rows]) > np.log(limit))[keep]
                persistence = (flows[site].reindex(pd.DatetimeIndex([r["issued"] for r in rows])).to_numpy()
                               >= limit)[keep]
                event = obs[keep] >= limit
                if event.sum() == 0:
                    continue
                prob_rows.append(pd.DataFrame({"site": site, "level": level, "lead": lead, "prob": prob,
                                               "event": event}))
                for a in COST_LOSS:
                    best = max(economic_value(prob > p, event, a) for p in PROB_GRID)
                    value_rows.append({"site": site, "level": level, "lead": lead, "cost_loss": a,
                                       "probability_best": best, "probability_at_p_eq_a":
                                       economic_value(prob > a, event, a),
                                       "median_forecast": economic_value(median_alert, event, a),
                                       "persistence": economic_value(persistence, event, a)})
            # alert rules on the issue-day timeline, all leads together
            issued = pd.DatetimeIndex(sorted({r["issued"] for r in per_lead[1]}))
            prob_by_lead = np.full((len(issued), len(LEADS)), np.nan)
            for k, lead in enumerate(LEADS):
                p_lead = pd.Series(exceed_probability(per_lead[lead], limit),
                                   index=pd.DatetimeIndex([r["issued"] for r in per_lead[lead]]))
                prob_by_lead[:, k] = p_lead.reindex(issued).to_numpy()
            obs_issue = flows[site].reindex(issued).to_numpy() >= limit
            next_obs = np.column_stack([flows[site].reindex(issued + pd.Timedelta(days=k)).to_numpy() >= limit
                                        for k in LEADS]).any(axis=1)
            if obs_issue.sum() == 0:
                continue
            for rule in ["single", "persistence", "hysteresis"]:
                for p in [0.1, 0.2, 0.3, 0.5, 0.7]:
                    rule_rows.append({"site": site, "level": level, "rule": rule, "p": p,
                                      **score_rule(alert_states(prob_by_lead, rule, p), obs_issue, next_obs)})
    values = pd.DataFrame(value_rows)
    rules = pd.DataFrame(rule_rows)
    probs = pd.concat(prob_rows, ignore_index=True)
    values.to_csv(RESULTS / "economic_value.csv", index=False)
    rules.to_csv(RESULTS / "alert_rules.csv", index=False)

    # pooled summaries
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        brier = probs.groupby(["level", "lead"]).apply(
            lambda g: pd.Series({"n_events": int(g.event.sum()), "brier": np.mean((g.prob - g.event) ** 2),
                                 "brier_skill_vs_base_rate": 1 - np.mean((g.prob - g.event) ** 2)
                                 / (g.event.mean() * (1 - g.event.mean())),
                                 "mean_prob_on_event_days": g.prob[g.event].mean(),
                                 "mean_prob_on_other_days": g.prob[~g.event].mean()}))
        brier.to_csv(RESULTS / "probability_scores.csv")
        print(brier)
        pooled_value = values.groupby(["level", "lead", "cost_loss"])[
            ["probability_best", "probability_at_p_eq_a", "median_forecast", "persistence"]].mean()
        summary = pooled_value.reset_index()
        summary = summary[summary.cost_loss.isin([0.05, 0.1, 0.2, 0.3, 0.5, 0.7])]
        print(summary.to_string(index=False))
        pooled_rules = rules.groupby(["level", "rule", "p"])[
            ["events", "events_warned", "mean_lead_days", "alert_episodes", "false_episodes", "switches",
             "alert_days"]].sum(numeric_only=True)
        pooled_rules["mean_lead_days"] = rules.groupby(["level", "rule", "p"]).apply(
            lambda g: np.average(g.mean_lead_days, weights=g.events))
        pooled_rules["hit_rate"] = pooled_rules.events_warned / pooled_rules.events
        pooled_rules["false_alarm_ratio"] = pooled_rules.false_episodes / pooled_rules.alert_episodes
        pooled_rules.to_csv(RESULTS / "alert_rules_pooled.csv")
        print(pooled_rules)


if __name__ == "__main__":
    main()
