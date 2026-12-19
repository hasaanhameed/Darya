# E2: Non-graph neural baselines

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked how much a neural sequence model adds over the E1 baselines when it has no river graph. **On this data, nothing.**

- **A neural network on its own does worse than a straight line.** The best pure network (GRU on each node's last 30 days, plus the last 3 days of upstream flows) reaches a persistence-NSE of only about **0.1** at Jinnah and Chashma. E1's ridge gets about **0.4**. With 1,000 training days per series, the network does not learn the simple linear relation between upstream and downstream flow in a small training budget, and its extra freedom mostly adds noise (seed-to-seed spread 0.06–0.11).
- **A ridge forecast with a neural correction on top ties ridge.** The hybrid (ridge plus a small network that learns only what ridge misses) scores 0.38–0.45 at the main stem, the same as ridge. Its change over ridge at lead 2 is within ±0.01 at the main stem, with all intervals including zero except two small negatives (Jinnah 2025: −0.008, Mangla outflow 2025: −0.08). So: no clear difference.
- **Upstream information matters, and it is mostly linear.** Own history only gives −0.07…0.10 at the main stem; adding upstream flows as plain inputs gives 0.09–0.14; ridge-style linear use of them gives 0.4.
- **Hiding half of the past observations while training (the Nearing 2022 trick) costs accuracy** when nothing is missing at test time (main stem 0.00–0.08 against 0.09–0.14 without hiding). It is a robustness tool; E5 tests it where gauges go dark.
- **Removing all flow inputs** leaves a model that is only slightly worse than own-history-only at the headwaters, because the last known flow is still the anchor of the forecast.
- **A 60-day window gives the same scores as 30 days.** Hidden-state concatenation of upstream nodes (E2a) is no better than plain upstream inputs.
- **Not run:** recursive one-step forecasting versus the direct three-lead head. Over three leads it would only re-feed the model's own forecast, and the direct head already ties ridge; it is left out to save compute and is listed in "next".

How sure: with two test seasons and about 90 monsoon days each, only large differences show. The gaps between pure networks and ridge are large (0.3 at the main stem) and consistent in both years. The ridge-versus-hybrid tie is tight (intervals within ±0.02 at the main stem).

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config | `experiments/configs/E2.toml`; code `app/forecast/{sequence_data,neural_models,neural_training,neural_experiment}.py`, `scripts/run_experiment_e2.py` |
| Model | one shared GRU (hidden 16, dropout 0.3, weight decay 1e-3, lr 2e-3, batch 64) over all 21 nodes; one head per target series with a direct 3-lead output; targets are the standardised log change from the last known flow (ADR-039). Pure arms add a linear path from the last 3 days of the node's own and measured upstream flows |
| Inputs | 6 channels per node (outflow, inflow, level, GloFAS, IMERG catchment and local rain) with known-flags, read through the as-of lags; sin/cos of day of year; node type |
| Development | hidden size, dropout, weight decay, epochs and the hybrid design were chosen on the supplementary years 2023, 2024, 2026 only (three short grids, 27 + 21 + 21 runs, not kept in the reports) |
| Folds, seeds | held-out 2022 and 2025; 5 seeds per arm (0–4); scores are seed means, forecasts are seed ensembles where marked |
| Compute | 315 s, 6 CPU processes |
| Command | `python -m scripts.run_experiment_e2` |

## 3. Figures
![Skill vs lead](skill_vs_lead.png)
![Heatmap hybrid](heatmap_hybrid.png)
![Hydrographs](hydrographs.png)
![Hybrid vs ridge](delta_vs_ridge_hybrid_ridge_plus_residual.png)
![Plain upstream vs ridge](delta_vs_ridge_e2a_upstream_plain_inputs.png)

## 4. Tables
`scores_by_group.csv` (median over series, seed-mean persistence-NSE, monsoon), `scores_by_series_seed_mean.csv` (with seed spread), `scores_by_series_ensemble.csv`, `delta_vs_ridge_lead2.csv`.

Main stem (median of Jinnah and Chashma outflow, monsoon, seed mean):

| Arm | 2022 lead 1/2/3 | 2025 lead 1/2/3 |
|---|---|---|
| ridge (E1) | 0.41 / 0.45 / 0.40 | 0.30 / 0.44 / 0.40 |
| hybrid ridge + residual | 0.41 / 0.45 / 0.39 | 0.38 / 0.43 / 0.40 |
| E2a upstream as plain inputs | 0.14 / 0.11 / 0.14 | 0.09 / 0.11 / 0.14 |
| E2a hidden-state concat | 0.14 / 0.08 / 0.12 | 0.10 / 0.14 / 0.18 |
| E2a window 60 days | 0.14 / 0.11 / 0.14 | 0.09 / 0.10 / 0.13 |
| E2b own history only | −0.07 / −0.02 / 0.10 | 0.05 / 0.09 / 0.13 |
| E2c hide 50% of past obs | 0.00 / 0.00 / 0.04 | 0.04 / 0.05 / 0.08 |
| E2c no flow inputs | −0.02 / −0.01 / 0.05 | 0.02 / 0.05 / 0.08 |

## 5. What this means for the next experiment
- **E3 has to test topology on the hybrid and on a pure network with no linear shortcut.** On the hybrid, the network's room to improve is small. On a pure GRU with no shortcut, a graph is the only way to see upstream, so that family is the clean test of "does topology help".
- The honest bar stays the E1 ridge. Mangla outflow in 2025 remains the case no model beats persistence on.
- **Surprise:** the weakness of the pure networks is partly a training-budget effect (linear relations are hard for a GRU with 12 epochs); that is itself a result for a small-data setting.
