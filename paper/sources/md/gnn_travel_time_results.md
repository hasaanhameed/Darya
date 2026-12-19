<!-- Converted from gnn_travel_time_results.docx. The original .docx is in ../docx/. -->

**Darya: GNN travel-time experiment**

Can a graph neural network learn how long water takes to travel between barrages?

Run on 16–17 December 2026. Branch exp/gnn-travel-time. Darya is a research support tool, not an official flood warning service.

# 1. What we did, in one paragraph

We built a small graph neural network over the 19 FFC river nodes. Each river link carries a learned delay: the model spreads its attention over 0 to 5 days of travel time, and that spread can change with how high the flow is. We wrote down the design and four pass marks before training anything, then trained it 45 times (9 flood seasons held out in turn, 5 random seeds each) and compared it with the best simple model from the earlier benchmark: a ridge regression that also reads upstream flows. Nothing was tuned after seeing results.

# 2. How to read the numbers

- **pNSE.**  How much better than 'tomorrow = the last value we know'. 0 means no better; +0.20 means 20% less squared error; negative means worse.

- **Lead.**  How many days ahead the forecast is. A value for day d is assumed known on the morning of d+1.

- **Seeds.**  Each model was trained 5 times from different random starts. If the seeds disagree, the result is fragile.

- **Ridge + upstream.**  The benchmark winner. Our ridge reproduces the benchmark exactly (+0.14, +0.19, +0.23, +0.28 at leads 1, 2, 3, 5), so the comparison is fair.

# 3. Scoreboard

| # | Question | Pass mark | What we got | Result |
|---|---|---|---|---|
| G1 | Is the GNN more skilful overall? | Median pNSE at least 0.05 above ridge at lead 2 or 3, all seeds above | +0.025 at lead 2 and at lead 3; some seeds below ridge | FAIL |
| G2 | Does it catch rising floods at the lower barrages? | Beats ridge on rising days at 2 of Guddu, Sukkur, Kotri | Guddu +0.17 vs +0.56, Sukkur +0.00 vs +0.53, Kotri +0.25 vs +0.34 | FAIL |
| G3 | Does it learn a stable travel time? (novelty) | Same peak delay in 4 of 5 seeds on 4 of 6 main-stem reaches | 6 of 6, all seeds agree; but peaks mostly do not match published delays | PASS (weak) |
| G4 | Report everything | Every node and lead, Tarbela and Mangla on their own | 76 node-leads reported; GNN below ridge at 45 | Done |

# 4. Each question explained

## G1. Overall skill

| Lead (days) | Ridge + upstream | GNN (mean of seeds) | Difference | Seed range |
|---|---|---|---|---|
| 1 | +0.14 | +0.12 | -0.014 | -0.044 to +0.004 |
| 2 | +0.19 | +0.21 | +0.025 | -0.023 to +0.064 |
| 3 | +0.23 | +0.26 | +0.025 | -0.009 to +0.044 |
| 5 | +0.28 | +0.28 | -0.004 | -0.037 to +0.042 |

The GNN is a little better at leads 2 and 3, but only by half the margin we asked for, and not for every seed. At leads 1 and 5 it is level or slightly worse.

**Result: FAIL (gain +0.025, bar +0.05).**

## G2. Rising floods at Guddu, Sukkur and Kotri

| Barrage | Rising days | Ridge (2 hops) | GNN (mean of seeds) | GNN seed range |
|---|---|---|---|---|
| Guddu | 87 | +0.56 | +0.17 | -0.09 to +0.50 |
| Kotri | 286 | +0.34 | +0.25 | +0.16 to +0.35 |
| Sukkur | 189 | +0.53 | +0.00 | -0.12 to +0.22 |

This is where the GNN is weakest. Ridge reads the upstream flow directly at fixed lags. The GNN has to pass it through learned layers and loses most of the rise, and its seeds disagree a lot.

**Result: FAIL (0 of 3 barrages).**

## G3. Learned travel times (the novelty question)

![](media/gnn_travel_time_results/image01.png)

Figure 1. Learned delay on each main-stem reach (blue, mean of 5 seeds) against the published travel time (grey). Triangles show the learned delay in the low-flow and high-flow thirds of the data.

| Reach | Published (days) | Peak lag, 5 seeds | Expected delay | Low flow | High flow |
|---|---|---|---|---|---|
| Tarbela → Jinnah | 3 | 0/0/0/0/0 | 1.93 | 2.22 | 1.75 |
| Jinnah → Chashma | 0.5 | 0/0/0/0/0 | 1.94 | 2.30 | 1.75 |
| Chashma → Taunsa | 2.5 | 0/0/0/0/0 | 1.70 | 1.84 | 1.60 |
| Taunsa → Guddu | 4 | 1/1/1/1/1 | 1.96 | 2.39 | 1.79 |
| Guddu → Sukkur | 1 | 0/0/0/0/0 | 1.74 | 1.92 | 1.64 |
| Sukkur → Kotri | 3 | 4/4/4/4/4 | 3.08 | 3.16 | 3.02 |

- **Stable, but mostly not physical.**  Every seed picks the same peak, but on 4 of 6 reaches that peak is 0 days. Lag 0 is the model's own same-day forecast of the upstream node, so it is leaning on that rather than on a real travel time. Only Sukkur → Kotri (4 days vs 3 published) is close.

- **Weak preferences.**  The strongest lag gets 0.23–0.29 of the attention, where 0.17 would mean no preference at all.

- **Faster at high flow.**  On all 6 main-stem reaches, in all 5 seeds, the learned delay is shorter when flow is high (by 0.1 to 0.6 days). Flood waves really do travel faster at high flow, so this direction is physical. It is the one finding we would call new, and it is modest.

**Result: PASS on the letter of the bar (6 of 6 stable), weak in substance.**

## G4. Every node, and the two dams

The GNN beats ridge at 7 to 9 of the 19 nodes at each lead. Where it wins, it is mostly because ridge fails badly there (Taunsa, Islam, Trimmu, Rasul, Sidhnai, Panjnad). The GNN never collapses like that, so it is the steadier model, but it is less sharp on the main stem. The full table is in results/g4_leaderboard_all_nodes.csv.

| Dam | Lead 1 | Lead 2 | Lead 3 | Lead 5 |
|---|---|---|---|---|
| Tarbela: ridge / GNN | +0.20 / -0.06 | +0.20 / -0.05 | +0.21 / -0.03 | +0.29 / +0.01 |
| Mangla: ridge / GNN | +0.13 / +0.09 | +0.27 / +0.17 | +0.22 / +0.16 | +0.22 / +0.13 |

At Tarbela the GNN is no better than persistence; at Mangla it trails ridge. Dam inflows come from snowmelt and rain upstream of the network, which the graph has no data for.

**Result: reported in full.**

## Extra: the GNN with GloFAS inputs

| Lead (days) | Ridge + upstream + GloFAS | GNN + GloFAS (mean of seeds) | Difference | Seed range |
|---|---|---|---|---|
| 1 | +0.20 | +0.06 | -0.141 | -0.196 to -0.109 |
| 2 | +0.25 | +0.11 | -0.140 | -0.191 to -0.109 |
| 3 | +0.30 | +0.14 | -0.157 | -0.210 to -0.097 |
| 5 | +0.28 | +0.14 | -0.137 | -0.181 to -0.069 |

GloFAS helps the ridge model but hurts the GNN: every seed is clearly below ridge, by about 0.14 at every lead. With a third input and only 8 training seasons, the small model seems to overfit. The learned delays are less stable here (3 of 6 main-stem reaches), but delays are again shorter at high flow on 5 of 6 main-stem reaches in all seeds; Sukkur to Kotri is the exception. Result: extra, no pass mark; clearly worse than ridge.

# 5. What improved, and what is still open

- **The bet, as pre-registered:**  the GNN is not a better forecaster than ridge with upstream inputs. G1 and G2 are a negative result and are reported as one. Adding GloFAS makes the gap wider, not smaller.

- **The novelty:**  a learned delay that is shorter at high flow on every main-stem reach and every seed (5 of 6 reaches in the GloFAS version). The delay values themselves are not a reliable estimate of travel time.

- **What the GNN is good for:**  it does not break down at the nodes where ridge goes badly wrong, which may make it useful in an ensemble with ridge.

- **Open:**  forcing the model to use past upstream values only (no lag 0) would test whether real travel times appear. That would be a new, separately pre-registered experiment.
