# GNN travel-time bet: results

Run on 2026-12-16/17 against the bet and pass bars in [PLAN.md](PLAN.md), which were committed before any model ran.
Code: `run_gnn.py` (training), `run_baselines.py` (ridge), then `score_gnn.py`. Tables and chart: [results/](results/).

**Setup, stated once:** 19 FFC nodes, Jul–Oct 2014–2018 and 2020–2023, leave-one-season-out (9 folds), 5 seeds per fold.
An FFC value for day d is known on the morning of d+1. Score is pNSE = 1 − SSE(model) / SSE(persistence): 0 is as good as
"tomorrow = last known day". The ridge baseline reproduces the FFC benchmark exactly (median +0.14 / +0.19 / +0.23 / +0.28
at leads 1 / 2 / 3 / 5), so the comparison is like for like. Darya is a research support tool, not an official flood warning.

## Verdicts

| Bar | Pass mark | What we got | Verdict |
|---|---|---|---|
| G1 Skill | Median pNSE ≥ ridge+upstream + 0.05 at lead 2 or 3, every seed above ridge | Lead 2 +0.025 (seeds −0.023 to +0.064); lead 3 +0.025 (seeds −0.009 to +0.044) | Fail |
| G2 Rising limb | Rising-day lead-2 pNSE ≥ ridge (2-hop) at 2 of Guddu, Sukkur, Kotri | Guddu +0.17 vs +0.56; Sukkur +0.00 vs +0.53; Kotri +0.25 vs +0.34 | Fail |
| G3 Novelty | Same peak lag in ≥ 4 of 5 seeds at ≥ 4 of 6 main-stem reaches | 6 of 6, all 5/5 seeds; but peaks do not match published delays (see below) | **Pass** (weak) |
| G4 Reporting | Every node and lead, Tarbela and Mangla separately | 76 node-leads; GNN below ridge at 45 | Done |

**Short version:** the GNN does not beat a ridge model with upstream inputs. Its learned delays are perfectly repeatable
across seeds, but they mostly do not match published travel times, so G3 passes on the letter of the bar, not its spirit.
One finding holds up: on all 6 main-stem reaches, in all 5 seeds, the learned delay is shorter at high flow than at low flow.

## G1: overall skill vs ridge + upstream

Median pNSE over the 19 nodes. GNN is the mean over seeds of each seed's median; seed range in brackets.

| Lead (days) | Ridge + upstream | GNN | Difference |
|---|---|---|---|
| 1 | +0.138 | +0.124 | −0.014 (−0.044 to +0.004) |
| 2 | +0.189 | +0.215 | +0.025 (−0.023 to +0.064) |
| 3 | +0.232 | +0.258 | +0.025 (−0.009 to +0.044) |
| 5 | +0.281 | +0.277 | −0.004 (−0.037 to +0.042) |

The median gain at leads 2–3 is half the +0.05 bar, and some seeds fall below ridge. The 5-seed ensemble (extra, not a
pass bar) does a little better: median +0.25 at lead 2 and +0.31 at lead 3 on the leaderboard days.

## G2: rising days at the lower barrages

Lead-2 pNSE on days when the true flow rose more than 5% above the last known value, vs ridge with 2 hops of upstream input.

| Barrage | Rising days | Ridge (2-hop) | GNN (mean of seeds) | GNN seed range |
|---|---|---|---|---|
| Guddu | 87 | +0.56 | +0.17 | −0.09 to +0.50 |
| Sukkur | 189 | +0.53 | +0.00 | −0.12 to +0.22 |
| Kotri | 286 | +0.34 | +0.25 | +0.16 to +0.35 |

This is where the GNN is weakest. The ridge reads the upstream flow directly with fixed lags; the GNN has to route it
through learned message passing and loses most of the rise. Seeds also disagree a lot here.

## G3: learned delays per main-stem reach

![Learned vs published delay](results/learned_vs_published_delay.png)

| Reach | Published (days) | Peak lag, 5 seeds | Expected delay (mean) | Low flow | High flow |
|---|---|---|---|---|---|
| Tarbela → Jinnah | 3 | 0/0/0/0/0 | 1.93 | 2.22 | 1.75 |
| Jinnah → Chashma | 0.5 | 0/0/0/0/0 | 1.94 | 2.30 | 1.75 |
| Chashma → Taunsa | 2.5 | 0/0/0/0/0 | 1.70 | 1.84 | 1.60 |
| Taunsa → Guddu | 4 | 1/1/1/1/1 | 1.96 | 2.39 | 1.79 |
| Guddu → Sukkur | 1 | 0/0/0/0/0 | 1.74 | 1.92 | 1.64 |
| Sukkur → Kotri | 3 | 4/4/4/4/4 | 3.08 | 3.16 | 3.02 |

How to read this honestly:

- **Stable, but mostly not physical.** Peaks agree in 5 of 5 seeds everywhere, but 4 of 6 reaches peak at lag 0.
  Lag 0 is the model's own same-day forecast of the upstream node, so the model is leaning on that, not on a travel time.
  Only Sukkur → Kotri (4 days vs 3 published) lands near the published value.
- **The attention is broad.** Peak weights average 0.23–0.29, where 0.17 means no preference among the 6 lags.
  Expected delays of about 2 days sit close to the 2.5 a flat profile would give.
- **Faster at high flow.** On all 6 main-stem reaches, in all 5 seeds, expected delay is shorter in the high-flow tercile
  than the low-flow one (by 0.1–0.6 days). Flood waves do travel faster at high flow, so the direction is physical.
  On the 12 tributary edges the pattern is mixed (shorter at high flow in 5 of 5 seeds on 4 edges, longer in 5 of 5 on 4, split on 4).

## G4: every node and lead

Full table: [results/g4_leaderboard_all_nodes.csv](results/g4_leaderboard_all_nodes.csv) (days shared by all models).
The GNN beats ridge + upstream at 7–9 of 19 nodes per lead. Where it wins, it is because ridge fails badly, not because the
GNN is sharp: Taunsa (lead 3: ridge −2.84, GNN +0.28), Islam, Trimmu, Rasul (lead 1), Sidhnai and Panjnad. The GNN never
collapses the way ridge does at those nodes, so it is the more robust model, but it is less sharp on the main stem.

**Dams, reported separately:**

| Dam | Lead 1 | Lead 2 | Lead 3 | Lead 5 |
|---|---|---|---|---|
| Tarbela: ridge / GNN | +0.20 / −0.06 | +0.20 / −0.05 | +0.21 / −0.03 | +0.29 / +0.01 |
| Mangla: ridge / GNN | +0.13 / +0.09 | +0.27 / +0.17 | +0.22 / +0.16 | +0.22 / +0.13 |

The GNN is no better than persistence at Tarbela and below ridge at Mangla. Dam inflows are driven by snowmelt and rain
upstream of the network, which the graph has no inputs for.

## GloFAS variant (extra)

Same GNN with GloFAS discharge (known up to t−1) as a third input channel, on 2015–2023 (8 folds, 5 seeds), against ridge +
upstream + GloFAS. Tables: [results/glofas_medians.csv](results/glofas_medians.csv),
[results/glofas_delays_summary.csv](results/glofas_delays_summary.csv).

| Lead (days) | Ridge + upstream + GloFAS | GNN + GloFAS | Difference (seed range) |
|---|---|---|---|
| 1 | +0.200 | +0.059 | −0.141 (−0.196 to −0.109) |
| 2 | +0.247 | +0.107 | −0.140 (−0.191 to −0.109) |
| 3 | +0.300 | +0.142 | −0.157 (−0.210 to −0.097) |
| 5 | +0.278 | +0.141 | −0.137 (−0.181 to −0.069) |

GloFAS helps ridge but hurts the GNN: every seed is clearly below ridge at every lead. The extra channel looks like
more for a small model to overfit on 8 seasons. Delays are less stable here (3 of 6 main-stem reaches stable), but the
high-flow pattern mostly repeats: delay is shorter at high flow on 5 of 6 main-stem reaches in all 5 seeds
(Sukkur → Kotri is the exception).

## What this means

- As pre-registered, the GNN is not a better forecaster than ridge + upstream on this data. That is a negative result
  for G1 and G2 and is reported as such. Adding GloFAS makes the gap wider, not smaller.
- The novelty claim is narrow: a learned, flow-dependent delay that is shorter at high flow on every main-stem reach and
  every seed, repeated on 5 of 6 reaches in the GloFAS variant. The delays themselves are not a reliable estimate of
  travel time.
- Nothing was tuned after seeing results; architecture and hyperparameters are exactly as written in PLAN.md.
