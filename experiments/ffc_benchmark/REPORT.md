# FFC flood-season benchmark: results

Run on 2026-12-16 against the bets and pass bars in [PLAN.md](PLAN.md), which were committed before any model ran.
Code: `run_bet1_leaderboard.py`, then `run_bets_2_to_8.py`. Tables: [results/](results/).

**Assumption, stated once:** an FFC daily value for day d is treated as known on the morning of d+1, the same as WAPDA.
A forecast issued on morning t uses data up to t-1 only. If FFC actually publishes later than that, every skill below is optimistic.

**Score:** pNSE = 1 − SSE(model) / SSE(persistence). 0 means as good as "tomorrow = last known day"; above 0 is better.
Leave-one-season-out over 9 seasons (Jul–Oct 2014–2018, 2020–2023). Intervals are 95% from 10-day block bootstrap.

## Verdicts

| Bet | Pass bar | Result | Verdict |
|---|---|---|---|
| 1 Graph inputs | Graph ridge clearly beats own-lag ridge at lead 2 at ≥ half of nodes with an upstream node | 7 of 13 | **Pass** |
| 2 Downstream barrages | Rising-limb pNSE ≥ +0.20 at lead 2, CI > 0, at 3 of 4 | Guddu +0.55, Sukkur +0.53, Kotri +0.34 pass; Taunsa +0.21 but CI crosses 0 | **Pass** (3 of 4) |
| 3 Travel times | Best lag within 1 day of published at 4 of 6 reaches | 3 of 6 | Fail |
| 4 Flood onset | Hit rate ≥ 50% and false-alarm ratio ≤ 50% at lead 2 | 64 of 316 onsets warned (20%); 42 of 154 warnings false (27%) | Fail |
| 5 GloFAS input | Realistic GloFAS (to t-1) clearly improves lead-3 ridge at ≥ half of nodes | 10 of 18 | **Pass** |
| 6 Sentinel-1 water area | AUC ≥ 0.75 at ≥ half of reaches with both classes | 6 of 13 (median AUC 0.75) | Fail (by one reach) |
| 7 Dam releases | Lead-1 pNSE ≥ +0.10, CI > 0, at 2 of 3 dams | Tarbela +0.04, Mangla −0.12, Chashma −0.21 | Fail |
| 8 Intervals | 75–85% flood-day coverage at leads 1 and 2, width ≤ 1.5× plain | Best: flow-dependent 74% (lead 1), 69% (lead 2) | Fail |

## Bet 1: 19-node leaderboard

Median pNSE across the 19 nodes:

| Lead (days) | Climatology | Kernel ridge (graph) | Ridge (own lags) | Ridge (graph) |
|---|---|---|---|---|
| 1 | −7.35 | −6.22 | +0.03 | **+0.14** |
| 2 | −1.96 | −1.65 | +0.09 | **+0.19** |
| 3 | −0.98 | −0.81 | +0.12 | **+0.23** |
| 5 | −0.31 | −0.22 | +0.19 | **+0.28** |

Graph ridge beats persistence at 13 of 19 nodes at lead 1 and 16 of 19 at lead 3. Kernel ridge is worse than persistence at most nodes:
with a smaller tuning grid it does not beat a plain linear model on 9 seasons.
The largest gains from upstream inputs at lead 2 are Sukkur (+0.62 over own-lag ridge), Islam (+0.90) and Guddu (+0.39).
Taunsa, Trimmu and Rasul get worse with upstream inputs (Taunsa −0.87, a few large misses dominate it).

## Bet 2: downstream barrages

Graph ridge with up to two hops of upstream gauges, 10 days of lags. Lead 2, pNSE (95% CI):

| Barrage | All days | Rising-limb days | Peak days (top 10%) |
|---|---|---|---|
| Taunsa | −0.63 (−3.86, 0.68) | +0.21 (−0.36, 0.65) | +0.31 (−0.22, 0.72) |
| Guddu | +0.62 (0.43, 0.79) | +0.55 (0.41, 0.72) | +0.57 (0.38, 0.74) |
| Sukkur | +0.66 (0.47, 0.82) | +0.53 (0.25, 0.81) | +0.61 (0.40, 0.82) |
| Kotri | −0.05 (−0.70, 0.42) | +0.34 (0.09, 0.64) | −0.46 (−2.01, 0.26) |

Guddu and Sukkur keep pNSE of +0.4 to +0.7 out to lead 5. This is the strongest result of the benchmark.

## Bet 3: travel times (correlation of day-to-day changes)

| Reach | Published (days) | Best lag (days) |
|---|---|---|
| Tarbela → Jinnah | 3 | 1 |
| Jinnah → Chashma | 0.5 | 1 ✓ |
| Chashma → Taunsa | 2.5 | 2 ✓ |
| Taunsa → Guddu | 4 | 2 |
| Guddu → Sukkur | 1 | 1 ✓ |
| Sukkur → Kotri | 3 | 6 |

The daily data show faster travel than published on the upper reaches and slower to Kotri. Daily steps cannot resolve half-days.

## Bet 4: flood-onset warnings

Onset = first day of a run at or above the FFC Low threshold. A warning = the lead-2 forecast crosses Low while the last known day is below it.
The model is cautious: when it warns it is usually right (73% of warnings are near a real flood day),
but it misses 4 of 5 onsets because it rarely forecasts a jump across the threshold.

## Bet 5: GloFAS as an input (2015–2023, lead 3)

Adding GloFAS values up to t-1 clearly helps at 10 of 18 nodes (largest: Islam +0.28, Panjnad +0.20, Nowshera +0.12, Chashma +0.10).
Giving the model the target day's GloFAS (an "oracle" no real forecast has) also helps 10 nodes, and is not much better than the realistic version.
GloFAS is a reanalysis here, not an archived forecast, so this is an upper bound on what GloFAS forecasts could add.

## Bet 6: Sentinel-1 water area

AUC for "downstream node at or above Low on the pass day", 2022–2023 passes. Raw water area reaches 0.75 at 6 of 13 reaches.
The pre-registered sensitivity check (area divided by covered fraction) reaches 0.75 at 11 of 13. That suggests partial scenes, not the signal, cause most misses.
Six reaches never saw a flood day and cannot be scored.

## Bet 7: dam releases

Ridge on the dam's own outflow, inflow and level. Lead 1 does not beat persistence anywhere. Tarbela improves at longer leads (+0.11 at lead 2, +0.18 at lead 3, CIs above 0).
Releases are operator decisions; flows alone do not predict them a day ahead.

## Bet 8: intervals for graph ridge (nominal 80%)

| Lead | Method | All-day coverage | Flood-day coverage | Width vs plain |
|---|---|---|---|---|
| 1 | Plain residual quantiles | 80% | 70% | 1.00× |
| 1 | Flow-dependent | 79% | 74% | 1.12× |
| 1 | Adaptive conformal | 80% | 72% | 1.06× |
| 2 | Plain | 79% | 64% | 1.00× |
| 2 | Flow-dependent | 79% | 69% | 1.28× |
| 2 | Adaptive conformal | 81% | 68% | 1.17× |

All methods are well calibrated over all days. On flood days they improve on plain by 4–5 points but stay below 75%.
This is better than the 55–62% flood-day coverage of the earlier intervals, but not good enough for the bar.

## What this means

- Upstream gauges are the main source of skill, and mostly on the lower Indus (Guddu, Sukkur, Kotri rising limbs).
- GloFAS adds a modest, real gain at about half of the nodes.
- Warnings, dam releases and flood-day intervals are not solved. They need either onset-specific training, operator data, or a different error model.
