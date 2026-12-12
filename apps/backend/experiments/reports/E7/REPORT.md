# E7: State-updating ladder (data assimilation)

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

*Run by a delegated agent; numbers were spot-checked against `gain_by_series.csv` and `scores_by_series.csv`.*

## 1. Answer
We asked whether Darya behaves like a digital twin that is corrected by new observations, how much that correction is worth, and how fast the worth fades with lead time and down the river.

- **Observations remove most of the open-loop twin's error at lead 1, and the gain fades within 2 to 4 days.** The open-loop twin (rain, GloFAS and season only, no gauge flows) is far worse than persistence at leads 1–2 (persistence-NSE −1.1 to −12.5 at Jinnah, Chashma and Tarbela). A state update that nudges it with the last few days' errors removes about 90% of its squared error at lead 1 in 2022 and 60–80% in 2025.
- **The gain fades faster the further down the cascade, and faster in 2025 than in 2022.** Share of open-loop error removed by the gain-decay update, leads 1 / 2 / 3:

| Series | 2022 | 2025 |
|---|---|---|
| Tarbela outflow | 0.90 / 0.80 / 0.73 | 0.80 / 0.57 / 0.39 |
| Jinnah outflow | 0.93 / 0.78 / 0.61 | 0.62 / 0.26 / 0.11 |
| Chashma outflow | 0.87 / 0.74 / 0.44 | 0.63 / 0.18 / −0.12 |

  At Chashma in 2025 the update is already worse than the open loop by lead 3. The gain reaches 0 by lead 6 at Chashma in 2022.
- **Corrected twins are only about as good as persistence.** After the update the main stem reaches a persistence-NSE of 0.00–0.06 at leads 1–3 in 2022 and 0.02–0.15 in 2025 (all intervals include zero). A corrected twin is roughly "yesterday's flow plus the twin's own day-to-day change", and that change has no skill. The autoregressive E1 ridge is clearly better (0.33–0.54), because it learns from the last flows how much to move.
- **Graph residual propagation helps in 2022 but not in 2025.** It adds +0.12 to +0.21 persistence-NSE at Jinnah (leads 1–3, intervals above zero) and at Chashma lead 1 in 2022. In 2025 the effect is between −0.04 and +0.02. So graph propagation does not reliably slow the fade; the plan's rule (both years) gives "no clear difference".
- **The open-loop twin's own skill is not one stable number.** Monsoon NSE at Jinnah is −0.28 in 2022 and +0.49 in 2025 (RMSE 43% and 23% of mean flow); at Mangla outflow 2025 it is −146 (constant release). Rolling 30-day error and gain are in `open_loop_monitor_jinnah.png`; thresholds would need to be set per node.

How sure: two seasons of about 90 monsoon days each. The fade pattern (gain falls with lead, faster downstream) is the same in both years and for both updates. "Ridge beats the state update" holds in both years. The graph effect depends on the year, so treat it as unproven. Nothing was tuned on 2022 or 2025.

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config, code | `experiments/configs/E7.toml`; `app/forecast/{open_loop,state_updating,graph_propagation,state_update_experiment,assimilation_gain,assimilation_figures}.py`; `scripts/run_experiment_e7.py` |
| Folds | hold out one calendar year, 30-day purge; 2022 and 2025 primary, 2023, 2024, 2026 supplementary; choices scored on supplementary years only |
| Seeds | none (deterministic); the E2 hybrid is the E2 five-seed mean |
| Compute | about 210 s, 3 processes |
| Command | `python -m scripts.run_experiment_e7` from `apps/backend` |

**Ladder (names are the `model` column in `experiments/runs/E7/forecasts.csv.gz`):**
1. `e7_open_loop`: ridge on the absolute log1p flow of the target day using only GloFAS (lags 5–6), IMERG rain sums (lags 2–4, 5–14, 15–30) and seasonal harmonics for the node and its upstream nodes. It reads no gauge flow or level (a unit test checks this).
2. Autoregressive: `e7_autoregressive_ridge` (the E1 ridge, reproduced to 1e-10) and `e7_autoregressive_hybrid_e2`.
3. State update of the open loop, from residuals of the last 1–7 days: `e7_state_gain_decay` (fitted gain per lead times a decay-weighted mean) and `e7_state_kalman` (scalar hidden state, Kalman filter over 7 days).
4. Graph residual propagation (Jinnah and Chashma only): upstream open-loop residuals with a fitted travel lag (0–5 days) and fitted gains; `e7_graph_only` and `e7_state_plus_graph`.

**Assimilation gain** = 1 − SSE(rung) / SSE(open loop). Open-loop residuals used for fitting are out of fold. Leads 4–7 are computed only to see where the gain runs out (`fade_forecasts_leads1to7.csv.gz`).

## 3. Figures
`skill_vs_lead.png`, `gain_fade_cascade.png` (solid: gain-decay; dashed: state + graph), `heatmap_state_update.png`, `hydrographs.png`, `graph_effect_lead3.png`, `open_loop_monitor_jinnah.png`, `performance_diagram_low.png`.

![Skill vs lead](skill_vs_lead.png)
![Gain fade](gain_fade_cascade.png)
![Open loop monitor](open_loop_monitor_jinnah.png)

## 4. Tables
Persistence-NSE, monsoon, leads 1 / 2 / 3:

| Series | Year | Open loop | Ridge (E1) | E2 hybrid | State: gain-decay | State: Kalman | Graph only | State + graph |
|---|---|---|---|---|---|---|---|---|
| Jinnah | 2022 | −12.54 / −3.56 / −1.54 | 0.48 / 0.44 / 0.37 | 0.48 / 0.44 / 0.36 | −0.01 / 0.01 / 0.01 | −0.23 / −0.08 / −0.02 | −4.77 / −0.83 / −0.25 | 0.19 / 0.17 / 0.12 |
| Jinnah | 2025 | −1.59 / −0.31 / 0.04 | 0.15 / 0.33 / 0.31 | 0.31 / 0.32 / 0.32 | 0.02 / 0.02 / 0.15 | −0.02 / 0.03 / 0.16 | −0.54 / 0.17 / 0.27 | 0.04 / 0.00 / 0.13 |
| Chashma | 2022 | −6.58 / −2.60 / −0.71 | 0.35 / 0.45 / 0.43 | 0.35 / 0.45 / 0.43 | 0.03 / 0.06 / 0.04 | −0.12 / 0.00 / 0.03 | −1.58 / −0.42 / −0.14 | 0.16 / 0.23 / 0.06 |
| Chashma | 2025 | −1.55 / −0.16 / 0.22 | 0.45 / 0.54 / 0.49 | 0.44 / 0.54 / 0.48 | 0.07 / 0.05 / 0.12 | 0.01 / 0.02 / 0.13 | −0.29 / 0.12 / 0.28 | 0.04 / 0.01 / 0.09 |
| Tarbela outflow | 2022 | −8.89 / −3.88 / −2.49 | 0.06 / 0.09 / 0.12 | 0.02 / 0.06 / 0.11 | 0.05 / 0.04 / 0.05 | −0.01 / 0.02 / 0.04 | n/a | n/a |
| Tarbela outflow | 2025 | −3.83 / −1.19 / −0.38 | 0.06 / 0.10 / 0.19 | 0.05 / 0.10 / 0.15 | 0.02 / 0.07 / 0.16 | −0.09 / 0.01 / 0.12 | n/a | n/a |

Graph effect (state + graph minus gain-decay; 95% block bootstrap in brackets):

| Series | Year | Lead 1 | Lead 2 | Lead 3 |
|---|---|---|---|---|
| Jinnah | 2022 | +0.21 (0.05, 0.35) | +0.16 (0.05, 0.30) | +0.12 (0.02, 0.30) |
| Jinnah | 2025 | +0.02 (−0.02, 0.07) | −0.02 (−0.05, 0.01) | −0.02 (−0.04, 0.00) |
| Chashma | 2022 | +0.13 (0.02, 0.25) | +0.17 (−0.01, 0.37) | +0.02 (−0.07, 0.20) |
| Chashma | 2025 | −0.02 (−0.06, 0.03) | −0.04 (−0.08, 0.00) | −0.03 (−0.05, −0.01) |

Event CSI at FFC Low (leads 1 / 2 / 3, 2022 and 2025 pooled): ridge 0.98 / 0.80 / 0.68; gain-decay 0.93 / 0.73 / 0.57; Kalman 0.89 / 0.70 / 0.57; open loop 0.39 / 0.36 / 0.34. The graph rungs pool Jinnah and Chashma only and are not comparable.

Other tables: `gain_by_series*.csv`, `fade_by_group.csv`, `fade_along_cascade.csv`, `graph_effect_vs_state_update.csv`, `open_loop_skill.csv`, `fitted_parameters.csv`, `pnse_confidence_intervals.csv`, `categorical_scores_low.csv`, `scores_by_series.csv`.

## 5. What this means for the next experiment
- A plain "correct the residual" update does not reach the autoregressive ridge. Giving the update the open loop's own change as an input would be nearly the ridge, so it is a modelling choice for the developer.
- For E8: the gain fades faster at Chashma than at Jinnah, and graph propagation does not rescue it. The Jinnah → Chashma step is short (about 0.5 day), and the headwater errors are release decisions that a residual graph cannot anticipate.
- Monitoring: Darya can report the rolling open-loop error and gain, but needs per-node baselines.
- Surprises and data problems: Mangla outflow 2025 is constant; fitted travel lags differ between folds (Ghazi Barotha → Jinnah: 0 days in 2022, 4–5 in 2025), so they are not a measured travel time; the 2022 fold trains on 2023–2026 only.
- Not run: a neural open loop with GRU hidden-state adjustment.
