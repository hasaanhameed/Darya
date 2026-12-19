# E10: transfer and foundation models (feasible subset)

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number here describes past data only.*

## 1. Answer
We asked whether a model that has seen no Darya data (a zero-shot time-series foundation model) can match models trained on Darya's short record, and how fast skill grows with training years. **Zero-shot Chronos-Bolt, given only a series' own recent history, is about as good as persistence and clearly worse than the E1 ridge at the regulated main-stem nodes** (persistence-NSE at lead 2, small model, 128-day context: Jinnah and Chashma between −0.16 and +0.01, against 0.33 to 0.54 for the ridge). It comes **close to the ridge only for the two boundary-inflow series** (Mangla inflow 0.25 against 0.23 in 2025, Tarbela inflow 0.08 to 0.10 against 0.11 to 0.13), and at the regulated headwater outflows it is no better than persistence. In words: the direction predicted by the literature (transfer helps natural headwater flows, fades at barrages) is visible, but the gap at the main stem is mostly **upstream information that Chronos never sees**, not a transfer effect. The **learning curve** shows the main-stem ridge needs about 2 to 3 other years (persistence-NSE 0.35 to 0.44 in 2022, 0.40 and 0.38 in 2025, against 0.45 and 0.44 with all four other years), while headwater and boundary-inflow series barely change with more years. How sure: low to moderate. Only 7 series, two test monsoons, 4 to 5 measured years in total, and the Mangla release series is unstable. Routes (b) and (c) were not possible (section 2).

## 2. Setup
| | |
|---|---|
| Dataset | `data/derived/forecast_dataset/observations_4950843294d9.csv`, sha256 prefix `4950843294d9` |
| Targets and leads | the 7 series of `app/forecast/targets.py`, leads 1, 2, 3 (days T, T+1, T+2, issue at 08:00 PKT on T) |
| Folds | held-out years 2022 and 2025 (primary), 2023, 2024, 2026 (supplementary, in the CSVs). All models are scored on **identical rows**: persistence and ridge from `experiments/runs/E1/forecasts.csv.gz`, other models on the same rows. 2022 keeps 2,851 rows (E1: 3,124) because Chronos needs at least 14 known context days and the record starts on 1 Jul 2022; 2023 keeps 1,448 of 1,952 |
| Seeds | 0 (torch and numpy). Chronos inference is deterministic and the ridge has no randomness; nothing is sampled |
| Compute | CPU only, 3 threads, shared machine. Chronos: tiny 13 s (ctx 64) and 17 s (ctx 128), small 37 s and 38 s for all series and folds; learning curve 121 s; whole script 302 s (plus a one-off weight download of about 220 MB). Timings vary with other jobs on the machine |
| Code | `app/forecast/foundation_models.py`, `app/forecast/learning_curve.py`, `scripts/run_experiment_e10.py`, `experiments/configs/E10.toml`; tests in `tests/forecast/test_foundation_models.py` and `test_learning_curve.py` |
| Command | `python -m scripts.run_experiment_e10` (from `apps/backend`); run notes in `run_notes.json` |

**Route (a), zero-shot Chronos-Bolt.** Models `amazon/chronos-bolt-tiny` (revision `a0e552de`) and `amazon/chronos-bolt-small` (revision `772f3d25`), Apache-2.0, package `chronos-forecasting` 3.0.0. The context is the series' last 64 or 128 days read through `AsOfView.lagged(k)` for k = 128 … 1, so it ends on day T−1 and nothing newer is visible (unit tests check this, including a series with a 5-day minimum lag). The model forecasts 3 steps, which are days T, T+1, T+2. We use the median forecast, in cfs, floored at 0. Contexts with fewer than 14 known days are skipped. Gaps are left empty (the model masks them). Leading empty values are cut. There is no fine-tuning and no covariates. **Headline setting, chosen before any score was seen: small model, 128 days.** The other three settings are in the CSVs (they differ from it by up to about 0.15 persistence-NSE at single series and do not change the story).

Installing Chronos added only packages (`transformers` 5.26.0, `huggingface_hub` 2.6.0, `accelerate`, `safetensors`, `tokenizers`, `einops` and others) and left torch 2.15.0, numpy 2.5.5, pandas 3.0.6 and scipy 1.18.1 unchanged (checked with `pip freeze` before and after).

**Route (b), fine-tuning with covariates: not done.** It would need a covariate-capable model (Chronos-2 or a TimesFM or Moirai variant), more downloads and weights than agreed, and a rainfall covariate set aligned to as-of rules. With about 1,000 usable training days per node, fine-tuning a transformer would overfit or just learn persistence. Left for a later, agreed run.

**Route (c), pretraining on Caravan or LamaH-CE: not done.** There is no access to those datasets in this environment, no mapping of Darya's nodes onto catchment attributes, no static basin descriptors for Darya nodes, and the compute (multi-hour GPU pretraining) is not available. Caravan and LamaH-CE are also mostly unregulated small basins, which differ from dam and barrage outflow series.

**Route (d), Darya-only training** is the E1 ridge (alpha chosen as in E1).

**Learning curve.** The E1 ridge (same features, same alpha grid, same selection rule) trained on only the nearest k other years: k = 1, 2, 3 and all other years (the plan's "3, 5, 8 years" are not possible with 4 to 5 measured years). Years are ordered by distance to the test year (earlier year first on a tie), so for 2022 the order is 2023, 2024, 2025, 2026 and for 2025 it is 2024, 2026, 2023, 2022. The 30-day purge still applies. The alpha is chosen only from those same years (plus the validation year being scored). As a check, "all other years" reproduces the E1 ridge to 1e-10. `ridge_last<k>` columns in the CSVs.

## 3. Figures
Learning curve (persistence-NSE at lead 2, monsoon, mean over the series of each group, Mangla outflow included):

![learning curve](learning_curve.png)

Chronos against ridge by group (lead 2):

![chronos vs ridge](chronos_vs_ridge_by_group.png)

Skill against lead per group: ![skill vs lead](skill_vs_lead.png)

Hydrographs at four series, lead 2: ![hydrographs](hydrographs.png)

Performance diagram, FFC Low: ![performance diagram](performance_diagram_low.png)

## 4. Tables
Full scores: `scores_by_series.csv`, `scores_by_group.csv`, `learning_curve_by_group.csv`, `learning_curve_training_size.csv` (rows and years used), `categorical_scores.csv`, `pnse_confidence_intervals.csv`.

**Persistence-NSE at lead 2, monsoon, per series** (persistence = 0; Chronos small, 128-day context)
| Series (group) | Year | Ridge | Chronos | Ridge last 1 | last 2 | last 3 | all |
|---|---|---|---|---|---|---|---|
| Tarbela outflow (headwater) | 2022 | 0.10 | −0.06 | 0.03 | 0.08 | 0.10 | 0.10 |
| Tarbela outflow | 2025 | 0.10 | 0.03 | 0.08 | 0.10 | 0.10 | 0.10 |
| Warsak outflow (headwater) | 2022 | 0.01 | −0.06 | 0.04 | 0.04 | 0.03 | 0.01 |
| Warsak outflow | 2025 | 0.14 | −0.07 | 0.14 | 0.15 | 0.15 | 0.14 |
| Mangla outflow (headwater) | 2022 | −0.24 | 0.01 | 0.05 | 0.05 | −0.22 | −0.24 |
| Mangla outflow | 2025 | −2.25 | −0.24 | −0.53 | −0.74 | −0.73 | −2.25 |
| Tarbela inflow (boundary) | 2022 | 0.11 | 0.08 | −0.00 | 0.09 | 0.11 | 0.11 |
| Tarbela inflow | 2025 | 0.13 | 0.10 | 0.14 | 0.12 | 0.11 | 0.13 |
| Mangla inflow (boundary) | 2022 | 0.24 | 0.10 | 0.13 | 0.22 | 0.24 | 0.24 |
| Mangla inflow | 2025 | 0.23 | 0.25 | 0.19 | 0.19 | 0.19 | 0.23 |
| Jinnah outflow (main stem) | 2022 | 0.46 | −0.06 | 0.11 | 0.33 | 0.43 | 0.46 |
| Jinnah outflow | 2025 | 0.33 | −0.03 | 0.26 | 0.32 | 0.31 | 0.33 |
| Chashma outflow (main stem) | 2022 | 0.45 | −0.16 | 0.27 | 0.37 | 0.45 | 0.45 |
| Chashma outflow | 2025 | 0.54 | 0.01 | 0.39 | 0.48 | 0.46 | 0.54 |

**Group means of persistence-NSE, lead 2, monsoon** (mean over the series of each group; for the headwater group the second figure leaves out Mangla outflow, whose persistence-NSE is dominated by a tiny denominator: it is a flat release series)
| Group | Year | Ridge | Chronos | Ridge last 1 | last 2 | last 3 | all |
|---|---|---|---|---|---|---|---|
| headwater | 2022 | −0.04 (0.06 without Mangla) | −0.03 (−0.06) | 0.04 | 0.06 | −0.03 | −0.04 |
| headwater | 2025 | −0.67 (0.12) | −0.09 (−0.02) | −0.10 | −0.17 | −0.16 | −0.67 |
| boundary inflow | 2022 | 0.17 | 0.09 | 0.06 | 0.16 | 0.18 | 0.17 |
| boundary inflow | 2025 | 0.18 | 0.17 | 0.16 | 0.16 | 0.15 | 0.18 |
| main stem | 2022 | 0.45 | −0.11 | 0.19 | 0.35 | 0.44 | 0.45 |
| main stem | 2025 | 0.44 | −0.01 | 0.32 | 0.40 | 0.38 | 0.44 |

The same table for the three other folds (2023, 2024, 2026) is in `learning_curve_by_group.csv`. Main-stem results with one training year are weak and uneven (2023 fold: −0.06), because the single nearest year can be a partial year, for example 73 training rows for Jinnah at lead 2 when 2023 is the only training year (it holds only September to December). The number of rows behind every point is in `learning_curve_training_size.csv`, so "k years" is not "k full years".

**Crossover.** Reading the three groups side by side (2022 and 2025):
- **Boundary inflow (natural-looking, upstream-most series):** Chronos is close to the ridge (0.09 and 0.17 against 0.17 and 0.18). The only series where Chronos beats the ridge, Mangla inflow 2025 (0.25 against 0.23), has an interval that spans the ridge's value, so this is not a clear difference.
- **Regulated headwater outflow (Tarbela, Warsak, Mangla outflow):** neither route beats persistence by more than about 0.1, and Chronos is below persistence at Warsak in both years (−0.06 and −0.07) and at Tarbela outflow in 2022 (−0.06). Releases are decided by operators, so history alone predicts little.
- **Regulated main stem (Jinnah, Chashma):** the ridge wins by about 0.45 persistence-NSE in both years, and the gap is bigger than any interval in `pnse_confidence_intervals.csv` (Chronos intervals contain 0 and sit well below the ridge's lower bounds at Chashma 2025 and Jinnah). This is expected, because the ridge uses Tarbela, Warsak and Ghazi Barotha outflows, and Chronos uses only the node's own past.

**Categorical scores** (outflow series, 2022 and 2025 and leads 1 to 3 pooled; matched within ±1 day; `categorical_scores.csv`)
| Category | Model | Hits | Misses | False alarms | POD | FAR | CSI |
|---|---|---|---|---|---|---|---|
| Low | persistence | 581 | 64 | 68 | 0.90 | 0.10 | 0.81 |
| Low | ridge | 569 | 76 | 50 | 0.88 | 0.08 | 0.82 |
| Low | Chronos small 128 | 571 | 74 | 74 | 0.89 | 0.11 | 0.79 |
| Low | ridge, last 1 year | 575 | 70 | 57 | 0.89 | 0.09 | 0.82 |
| Medium | persistence | 89 | 37 | 36 | 0.71 | 0.29 | 0.55 |
| Medium | ridge | 65 | 61 | 9 | 0.52 | 0.12 | 0.48 |
| Medium | Chronos small 128 | 75 | 51 | 26 | 0.60 | 0.26 | 0.49 |
| Medium | ridge, last 1 year | 59 | 67 | 11 | 0.47 | 0.16 | 0.43 |

Categories cannot separate the models: there are only 126 observed Medium-or-above days, and persistence is as good as any of them on the Medium CSI. Persistence-NSE and the CIs above are the better guide.

## 5. What this means for the next experiment
- **Own-history foundation models add nothing to Darya's main-stem forecasts.** Whatever skill there is comes from upstream gauges, so graph or upstream-lag structure (E3, E8) is where to look. Zero-shot Chronos is still a cheap, no-training reference for natural-flow series and could be kept as a baseline row in the leaderboard (it needs a new library, see ADRs below).
- **Data needs differ by group.** The main-stem ridge reaches its plateau at about 2 to 3 other years, so extra years are worth more at barrages than at headwaters. Headwater and boundary-inflow series gain nothing from more years here. Because the Mangla outflow series is operator release data, "more data" can even hurt it (2025: −0.53 with one year, −2.25 with all four).
- **A fair foundation-model test still needs covariates (route b).** Without them the comparison is Chronos against a ridge that has more information. A fairer extra row, not run here, would be a ridge restricted to the node's own lags. Route (b) needs a decision on a covariate-capable model.
- **Caveats.** 7 series; 2 test monsoons; 4 to 5 measured years; 2022 and 2023 are partial years; Mangla outflow and Warsak are release or pass-through series (E0). Chronos was run at four settings, none chosen on test scores. Intervals are block-bootstrap (`pnse_confidence_intervals.csv`); no Chronos setting has an interval above zero in both years at any series (Mangla inflow 2025 is above zero in one year only).
