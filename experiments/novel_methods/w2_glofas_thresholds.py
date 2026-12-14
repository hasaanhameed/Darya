"""W2: can GloFAS flag floods where Darya has no flow sensor? Raw limits vs model-climate limits.

Most FFD sites (Guddu, Sukkur, Kotri, the Punjab barrages) have no WAPDA reading in Darya; GloFAS (modelled
discharge) is the only daily flow there. Model flow is biased, so comparing it with FFD's cusec limits directly can
miss or invent floods. EFAS and GloFAS avoid this by setting alert levels from the model's own climate (return periods
of its own simulated flow). Tested at the five WAPDA sites, where observed inflow is the truth (Jul 2022 - Oct 2026):

- raw: alert when GloFAS flow >= the FFD limit.
- quantile_mapped: alert when GloFAS flow >= the GloFAS value exceeded as often as the FFD limit is exceeded by
  observed flow, both counted on the other years only (leave one year out). Needs only a few years of observations
  at a nearby or similar site, or published flood frequencies.
- quantile_mapped_season: the same, using only June-September days.

Scored per day (hits, false alarms, critical success index) and per flood event (warned on any of its days).
Run from this folder: python w2_glofas_thresholds.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

from w1_alert_rules import LIMITS_CFS, OBSERVATIONS, onsets

RESULTS = Path(__file__).parent / "results" / "w2"
CFS_PER_M3S = 35.3147


def load():
    obs = pd.read_csv(OBSERVATIONS, usecols=["date", "node_id", "variable", "value"], parse_dates=["date"])
    wapda = obs[obs.variable == "inflow_cfs"].pivot(index="date", columns="node_id", values="value")
    glofas = obs[obs.variable == "discharge_m3s"].pivot(index="date", columns="node_id", values="value") * CFS_PER_M3S
    return wapda, glofas


def mapped_limit(observed, modelled, limit, train_mask):
    """GloFAS value whose exceedance frequency on training days equals that of the FFD limit in observations."""
    both = train_mask & observed.notna() & modelled.notna()
    frequency = (observed[both] >= limit).mean()
    if frequency == 0:
        return np.inf
    return modelled[both].quantile(1 - frequency)


def day_scores(alert, event):
    hits, false_alarms, misses = (alert & event).sum(), (alert & ~event).sum(), (~alert & event).sum()
    return {"event_days": int(event.sum()), "hits": int(hits), "false_alarm_days": int(false_alarms),
            "misses": int(misses), "hit_rate": hits / max(event.sum(), 1),
            "false_alarm_ratio": false_alarms / max(alert.sum(), 1), "csi": hits / max(hits + false_alarms + misses, 1)}


def event_hit_rate(alert, event):
    starts = onsets(event)
    warned = 0
    for s in starts:
        end = s
        while end < len(event) and event[end]:
            end += 1
        warned += alert[s:end].any()
    return len(starts), warned


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    wapda, glofas = load()
    days = wapda.index
    rows, bias_rows = [], []
    for site, limits in LIMITS_CFS.items():
        observed, modelled = wapda[site], glofas[site].reindex(days)
        ok = observed.notna() & modelled.notna()
        monsoon = days.month.isin([6, 7, 8, 9])
        bias_rows.append({"site": site, "monsoon_mean_obs_cfs": observed[ok & monsoon].mean(),
                          "monsoon_mean_glofas_cfs": modelled[ok & monsoon].mean(),
                          "daily_correlation": np.corrcoef(observed[ok], modelled[ok])[0, 1]})
        for level, limit in zip(["low", "medium"], limits):
            alerts = {name: pd.Series(False, index=days) for name in ["raw", "quantile_mapped",
                                                                         "quantile_mapped_season"]}
            alerts["raw"] = modelled >= limit
            for year in np.unique(days.year):
                test, train = days.year == year, days.year != year
                alerts["quantile_mapped"][test] = modelled[test] >= mapped_limit(observed, modelled, limit, train)
                alerts["quantile_mapped_season"][test] = modelled[test] >= mapped_limit(
                    observed, modelled, limit, train & monsoon)
            event = (observed >= limit)[ok].to_numpy()
            if event.sum() == 0:
                continue
            for name, alert in alerts.items():
                a = alert[ok].to_numpy()
                n_events, warned = event_hit_rate(a, event)
                rows.append({"site": site, "level": level, "method": name, **day_scores(a, event),
                             "events": n_events, "events_warned": warned})
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS / "detection_by_site.csv", index=False)
    pd.DataFrame(bias_rows).to_csv(RESULTS / "glofas_bias.csv", index=False)
    pooled = table.groupby(["level", "method"])[["event_days", "hits", "false_alarm_days", "misses", "events",
                                                  "events_warned"]].sum()
    pooled["hit_rate"] = pooled.hits / pooled.event_days
    pooled["false_alarm_ratio"] = pooled.false_alarm_days / (pooled.hits + pooled.false_alarm_days)
    pooled["csi"] = pooled.hits / (pooled.hits + pooled.false_alarm_days + pooled.misses)
    pooled["event_hit_rate"] = pooled.events_warned / pooled.events
    pooled.to_csv(RESULTS / "detection_pooled.csv")
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(pd.DataFrame(bias_rows).to_string(index=False))
        print(table[["site", "level", "method", "event_days", "hit_rate", "false_alarm_ratio", "csi", "events",
                     "events_warned"]].to_string(index=False))
        print(pooled)


if __name__ == "__main__":
    main()
