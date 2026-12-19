# E1: Strong simple baselines and the evaluation harness

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked how good simple methods are at forecasting flow 1–3 days ahead, because every later model has to beat them.

- **On the main stem, a linear model on upstream flows beats persistence clearly.** At Jinnah and Chashma the ridge model gains about **0.4 persistence-NSE** (median, monsoon, leads 1–3) in both 2022 and 2025. Persistence-NSE 0 means "no better than carrying yesterday's flow forward".
- **At the dams and the inflow boundaries the gain is small:** about 0.03–0.11 at the headwater dam outflows (Tarbela, Warsak, Mangla) and 0.10–0.19 at Tarbela and Mangla inflow, rising with lead. These are release decisions and snow-fed inflow, which yesterday's flow already predicts well.
- **Mangla outflow in 2025 is the clear failure.** Its monsoon release was held almost constant (7–10 thousand cfs, round numbers), so persistence was nearly perfect and every model that moves loses (ridge −2.25, LightGBM −12.2 at lead 2). A model for dam releases has to learn when to *not* move.
- **Damped trend, climatology and chained Muskingum do not help.** Trend is about 0 (it is persistence), climatology is far worse than persistence at leads 1–2, Muskingum is below ridge (median 0.08–0.19 at the main stem) and negative at Chashma in 2022.
- **LightGBM is no better than ridge.** Median main-stem gain 0.27–0.37 against ridge's 0.40–0.45, and it fails worse at Mangla 2025. So we keep ridge as the reference baseline for E2 onward.
- **Flood categories:** the models add nothing at High and above (only 5 High days exist, all in 2022). At Low and Medium, ridge and LightGBM are about as good as persistence (event CSI at lead 3, Low: persistence 0.67, ridge 0.68, LightGBM 0.67; Medium: 0.32, 0.21, 0.19). At Medium, persistence is better at leads 1 and 3 (CSI 1.00 and 0.32 against ridge's 0.79 and 0.21) and ridge is level at lead 2 (0.49 against 0.47).

How sure: the plan's rule is that a model is better only when its 95% block-bootstrap interval excludes zero in **both** 2022 and 2025. Ridge passes that rule at **Chashma, Jinnah and Tarbela outflow at all three leads**, and at Mangla inflow at lead 1. At Mangla outflow it is clearly *worse* than persistence in 2025 (interval below zero at all leads). Everything else is "no clear difference", because a monsoon is only about 90 days. The Diebold–Mariano test, Holm-corrected across the seven series, is stricter: it confirms the gain at Chashma and Jinnah in 2025 (leads 1–2) and at Chashma lead 1 in 2022 only.

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv` (E0 data plus Sentinel-1, ADR-038), sha256 `4950843294d9d6d6…` |
| Config | `experiments/configs/E1.toml` |
| Code | `app/forecast/{panel,tabular,baselines,evaluation,metrics,reporting}.py`, `scripts/run_experiment_e1.py` |
| Folds | hold out one year at a time; scored 2022 and 2025 (primary), also 2023, 2024, 2026 (supplementary). 30-day purge each side |
| Selection | ridge penalty and LightGBM size are chosen inside each fold on the supplementary years only; the primary years never decide a setting |
| Targets | outflow at Tarbela, Warsak, Mangla, Jinnah, Chashma; inflow at Tarbela and Mangla (ADR-032). Leads 1–3 are days T, T+1, T+2 |
| Seeds | LightGBM seed 0; other models are deterministic |
| Compute | 101 s on a laptop CPU |
| Command | `python -m scripts.run_experiment_e1` from `apps/backend` |

**Darya's current baselines:** there were none in the repository before E0, so E1 creates the first set.

**Models** (each fitted per series and lead, on the training years only):
persistence; persistence plus damped trend; day-of-year climatology; ridge (own last 3 days, own inflow/level, upstream outflows at lags 1–3, sin/cos of day of year); chained Muskingum (Jinnah from Tarbela plus Warsak, Chashma from Jinnah; held upstream flow); LightGBM on the ridge features. Ridge and LightGBM learn the log change from the last known value, so a prediction of 0 is persistence.

**Honest note on peeking:** the design of E1 was fixed before any score was seen. After seeing the primary-year results, no E1 setting was changed.

## 3. Figures
Skill against lead (median over the series of each group; persistence is the zero line):

![Skill vs lead](skill_vs_lead.png)

Ridge persistence-NSE per series and lead (monsoon):

![Heatmap](heatmap_ridge.png)

Observed, persistence and model flows at one boundary inflow, one dam, and two barrages, with FFC Low and Medium lines:

![Hydrographs](hydrographs.png)

Event detection at FFC Low and Medium (hits and false alarms matched within ±1 day, pooled over the outflow series in 2022 and 2025):

![Performance diagram Low](performance_diagram_low.png)
![Performance diagram Medium](performance_diagram_medium.png)

Ridge gain over persistence at lead 2 with 95% block-bootstrap intervals (10-day blocks):

![Ridge vs persistence](ridge_vs_persistence_lead2.png)

## 4. Tables
Full results: `scores_by_series.csv` (every model, series, lead, year, period), `scores_by_group.csv`, `categorical_scores.csv` (Low, Medium, High), `monsoon_peaks.csv`, `diebold_mariano_vs_persistence.csv`, `pnse_confidence_intervals.csv`.

Median persistence-NSE over the series of a group, monsoon, 2022 and 2025 pooled:

| Model | Group | Lead 1 | Lead 2 | Lead 3 |
|---|---|---|---|---|
| ridge | headwater | 0.03 | 0.06 | 0.11 |
| ridge | boundary inflow | 0.10 | 0.19 | 0.17 |
| ridge | main stem | **0.40** | **0.45** | **0.40** |
| lightgbm | headwater | 0.05 | 0.10 | 0.17 |
| lightgbm | boundary inflow | 0.07 | 0.18 | 0.19 |
| lightgbm | main stem | 0.37 | 0.31 | 0.27 |
| muskingum | main stem | 0.08 | 0.17 | 0.19 |
| persistence trend | main stem | 0.02 | 0.00 | 0.00 |
| climatology | headwater | −3.60 | −0.99 | −0.37 |

Ridge at the two main-stem series (monsoon):

| Series | Year | Lead 1 | Lead 2 | Lead 3 |
|---|---|---|---|---|
| Chashma outflow | 2022 | 0.35 | 0.45 | 0.43 |
| Chashma outflow | 2025 | 0.45 | 0.54 | 0.49 |
| Jinnah outflow | 2022 | 0.48 | 0.44 | 0.37 |
| Jinnah outflow | 2025 | 0.15 | 0.33 | 0.31 |

## 5. What this means for the next experiment
- **The bar for E2 and E3 is the ridge model, not persistence:** a neural model has to beat about 0.4 at the main stem and about 0.1–0.2 elsewhere.
- **Where baselines fail:** the dam outflows (release decisions, 2025 Mangla), and every High-category event (too few to score). The eastern-river flood of 2025 cannot be tested, because none of those rivers has measured flow (E0).
- **Surprise:** LightGBM, with the same inputs, is no better than a straight line. With only about 1,000 training days per series, simple models win, which matches Nevo 2022 in the plan.
- **Data problem:** WAPDA outflows are round numbers at the dams, so "forecasting the outflow" mostly means predicting an operator's next set-point. E8 (operator policy) addresses this directly.
- **Results table:** the cumulative table is in `experiments/reports/LEADERBOARD.md`.
