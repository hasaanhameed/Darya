# E3: Graph ablation, when does river topology help?

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked whether giving a neural model the river's shape (who is upstream of whom) improves forecasts in a regulated network. **On this data, no: topology does not help, and the controls prove it.**

- **The real river graph does no better than a reversed or random one.** In the pure network family (a GRU with no linear shortcut, where the graph is the only route to upstream information), the arm with *reversed* edges, which is nonsense physically, scores the best: +0.087 persistence-NSE over isolated nodes (averaged over series, both years), while the correct one-, two- and three-hop directed graphs give −0.03, +0.05 and +0.08, and five randomly rewired graphs give +0.00 to +0.05. All differences are within noise: the paired Wilcoxon test over 14 series-years has p between 0.19 and 0.76 for every directed, reach-weighted, learned and random arm. Only the reversed arm has p = 0.035, which is the wrong way round to be evidence for river topology (it says that *any* message passing helps a bit, as extra capacity or regularisation, not that the river direction matters).
- **Where the topology could help most, the main stem, the effect is small.** Median main-stem persistence-NSE at lead 2: isolated nodes −0.01 (2022) and 0.09 (2025); directed one, two, three hops −0.00 / 0.13, −0.00 / 0.13, −0.02 / 0.15; reach-weighted two hops −0.02 / 0.14; learned adjacency −0.04 / 0.11. These are about 0.4 below the E1 ridge (0.45 and 0.44).
- **On top of the ridge forecast (hybrid family), the graph changes nothing.** Every arm is within ±0.01 of the isolated one at the main stem (0.45 to 0.46 in 2022, 0.41 to 0.43 in 2025), at depths of 1 to 4 hops. Depth does not matter (the plan mentions 3 hops best and 4 worse in another study; here they are equal).
- **Hiding the upstream gauges' flow from the messages (arm B) changes nothing**: 0.45 and 0.42 at the main stem, the same as with them. So the network is not using upstream gauges' hidden states through the graph in a way that matters.
- **No node type benefits clearly.** Headwater and boundary-inflow scores move by at most a few hundredths between arms (headwater lead 2: 0.01 to 0.09 for arms against 0.00 and 0.08 for isolated nodes in the pure family).
- **A clean "topology does not help here" is the finding,** matching the European large-sample result in the plan (Kirschstein 2024), now for a regulated network with only six gauges. The honest reading is that this data cannot show a topology effect: the graph has 21 nodes but only six carry measurements, and the main-stem information that flows downstream is already captured by a simple lagged upstream flow (E1).

How sure: 2 test seasons, 90 days each, 5 seeds (pure) or 3 (hybrid). The random-graph arms have one seed each, over five graphs. Bootstrap intervals (`delta_by_arm_lead2.csv`) are above zero in at most 4 of the 14 series-year cells for any arm; the arm with most (4) is the reversed-edge control.

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config, code | `experiments/configs/E3.toml`; `app/forecast/{neural_models,neural_training,neural_experiment}.py`; `scripts/run_experiment_e3.py` |
| Families | **pure**: GRU only (hidden 16, dropout 0.3, 20 epochs), predicts the log change; **hybrid**: the same with the E1 ridge forecast as its starting point (15 epochs) |
| Arms | isolated; directed 1, 2, 3, 4 hops; reach-weighted (all upstream nodes) 1 and 2 hops; reversed (2 hops); learned adjacency (2 hops); five randomly rewired graphs with the same in-degree (2 hops); directed 2 hops and reach 1 hop with the upstream gauges' flows hidden from the messages |
| Graph | the 20 edges of `river_edges.csv` over 21 nodes; unmeasured nodes carry GloFAS and rain only |
| Seeds | 5 (pure), 3 (hybrid), random graphs 1 each |
| Folds | held-out 2022 and 2025 |
| Compute | 46 minutes, 4 processes (the machine was shared; two crashes from memory pressure were resumed from saved blocks) |
| Command | `python -m scripts.run_experiment_e3` |

## 3. Figures
![Depth curve](depth_curve.png)
![Pure family arms](arms_vs_isolated_pure_main_stem.png)
![Hybrid family arms](arms_vs_isolated_hybrid_main_stem.png)

## 4. Tables
`scores_by_group.csv`, `scores_by_series_seed_mean.csv`, `delta_by_arm_lead2.csv` (each arm against isolated nodes and against ridge, with bootstrap), `wilcoxon_vs_isolated.csv` (paired over series and years; the main-stem subset has only 4 pairs, too few for a test).

Pure family, mean change in persistence-NSE over isolated nodes (all series, both years, leads 1–3):

| Arm | Change | Wilcoxon p |
|---|---|---|
| directed, 1 hop | −0.026 | 0.76 |
| directed, 2 hops | +0.046 | 0.24 |
| directed, 3 hops | +0.084 | 0.50 |
| directed, 4 hops | +0.003 | 0.72 |
| reach-weighted, 2 hops | +0.057 | 0.50 |
| learned adjacency | −0.078 | 0.19 |
| reversed (control) | **+0.087** | 0.035 |
| random, mean of 5 graphs | +0.023 | 0.27–0.72 |

## 5. What this means for the next experiment
- **Skip graph machinery for now.** E4 and later use the hybrid with isolated nodes, or the ridge.
- **Topology might matter once downstream gauges exist** (Taunsa to Kotri); the test should be rerun then, with the same controls.
- **Data problem:** the plan's hypothesis (topology helps at downstream barrages and long leads) cannot be tested, because no measured barrage downstream of Chashma exists in our data.
