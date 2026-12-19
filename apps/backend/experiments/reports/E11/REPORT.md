# E11: GloFAS reanalysis benchmark

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number here describes past data only.*

## 1. Answer
We asked how GloFAS reanalysis compares with measured WAPDA flows at the same nodes, scored through the same harness as Darya's baselines (E1). **On its own, GloFAS is far worse than simply repeating yesterday's measured flow, even when it is given the target day, which a real forecast would not have.** The best of these variants is the one that starts from the last measured flow and adds only GloFAS's day-to-day change, and it is no better than persistence (median persistence-NSE about 0.0 to 0.1 on the main stem, and about −0.2 to 0.05 at the other groups). Raw and bias-corrected GloFAS are strongly negative (for example median −3.1 raw and −2.8 bias-corrected at the main-stem nodes in 2022, lead 2). GloFAS also misses the size of the measured flood peaks: near the measured peak day it reaches only 0.26 to 0.63 of the measured peak at the six nodes. The only legal way to use GloFAS (reanalysis for day d is known 5 days later) is as an extra input at lag 5 or more. A ridge model with those inputs scores the same as the E1 ridge (group medians within ±0.03, inside the intervals). So for these 7 series and 2 test years, **GloFAS reanalysis adds no measurable skill at 1 to 3 days**. How sure: moderately. This is 7 series, two test monsoons and a small training record. The Mangla outflow series (release figures) behaves differently and is flagged below.

**Label for the whole report.** Variants marked `_not_asof` read GloFAS for the target day, which becomes known only about 5 days later. They are **benchmarks using data not available at issue time (an upper bound for GloFAS reanalysis)** and can never be used as forecasts. Only `legal_*` variants respect the as-of rule.

## 2. Setup
| | |
|---|---|
| Dataset | `data/derived/forecast_dataset/observations_4950843294d9.csv`, sha256 prefix `4950843294d9` |
| GloFAS | table `discharge_m3s`, version 4.0 reanalysis at each node's grid cell, converted with 1 m³/s = 35.3147 cfs |
| Targets | the 7 series of `app/forecast/targets.py` (Ghazi Barotha is not scored), leads 1, 2, 3 (days T, T+1, T+2, issue 08:00 PKT on T) |
| Folds | held-out years 2022 and 2025 (primary); 2023, 2024, 2026 (supplementary, in the CSVs). Training rows exclude the held-out year and 30 days either side |
| Rows | all models are scored on **identical rows**: persistence and ridge come from `experiments/runs/E1/forecasts.csv.gz`, and any row where a model had no forecast is dropped for all (2022: 3,124 rows; 2025: 7,563 of E1's 7,605; the gap is a hole in GloFAS on 31 Dec 2024 and 1 to 7 Jan 2025) |
| Seeds | none needed (no randomness; the bootstrap uses seed 0) |
| Compute | about 1 minute on CPU |
| Code | `app/forecast/glofas_benchmark.py`, `scripts/run_experiment_e11.py`, `experiments/configs/E11.toml`; tests in `tests/forecast/test_glofas_benchmark.py` |
| Commands | `python -m scripts.run_experiment_e11` (from `apps/backend`) |

**Models**
| Name | What it does | As-of legal? |
|---|---|---|
| `persistence`, `ridge` | E1 baselines (ridge alpha chosen as in E1) | yes |
| `glofas_raw_not_asof` | GloFAS for the target day, in cfs | **no, uses day T+lead−1** |
| `glofas_bias_corrected_not_asof` | log1p(measured) = a + b·log1p(GloFAS), b kept at 0 or above (monotone), fitted per series, lead and fold on training rows only | **no** |
| `glofas_anchored_not_asof` | last measured value + (GloFAS on target day − GloFAS on day T−1), cfs, not below 0 | **no** |
| `legal_glofas_lag5_bias_corrected` | the same line, but applied to GloFAS for day T−5, read through `AsOfView.lagged(5)` | yes |
| `legal_ridge_with_glofas_lag5_6` | the E1 ridge plus GloFAS (log1p) at lags 5 and 6 for the node and all upstream nodes (the `glofas` feature group of `tabular.build_table`) | yes |

## 3. Figures
Persistence-NSE against lead (median over the series of each group, monsoon; persistence is the zero line; the axis is cut at −1, so the raw and bias-corrected GloFAS lines fall off the chart):

![skill vs lead](skill_vs_lead.png)

Peak ratio, GloFAS monsoon peak divided by the measured peak (the two largest values for Mangla outflow are not river flow, see section 4):

![peak ratio](peak_ratio.png)

Hydrographs at four series, lead 2 (observed, persistence, raw and bias-corrected GloFAS, ridge, with FFC Low and Medium lines for outflows):

![hydrographs](hydrographs.png)

Performance diagrams: [Low](performance_diagram_low.png), [Medium](performance_diagram_medium.png).

## 4. Tables
Full per-series scores for every model, lead, year and period: `scores_by_series.csv`; groups: `scores_by_group.csv`. Intervals: `pnse_confidence_intervals.csv`. Diebold-Mariano tests against persistence: `diebold_mariano_vs_persistence.csv`.

**Median persistence-NSE over series, monsoon, lead 2 (Mangla outflow left out of the median, see below)**
| Group | Year | ridge | legal ridge + GloFAS | anchored (not as-of) | bias-corrected (not as-of) | raw (not as-of) | legal bias-corrected lag 5 |
|---|---|---|---|---|---|---|---|
| headwater | 2022 | 0.06 | 0.05 | −0.04 | −1.90 | −2.70 | −2.85 |
| headwater | 2025 | 0.12 | 0.12 | 0.01 | −2.28 | −5.32 | −2.41 |
| boundary inflow | 2022 | 0.19 | 0.17 | −0.16 | −1.53 | −1.45 | −2.61 |
| boundary inflow | 2025 | 0.18 | 0.17 | 0.04 | −0.20 | −0.51 | −0.60 |
| main stem | 2022 | 0.45 | 0.43 | 0.01 | −2.79 | −3.07 | −3.61 |
| main stem | 2025 | 0.44 | 0.45 | 0.07 | −0.49 | −0.37 | −0.86 |

Leads 1 and 3 give the same ordering (see `scores_by_group.csv`). Persistence-NSE is unstable where persistence is almost perfect: at **Mangla outflow** (round-thousand release figures, mostly flat) the denominator is tiny, so GloFAS scores in the hundreds or thousands of negative. For a scale-free comparison use KGE and RMSE (lead 2, monsoon, `scores_by_series.csv`):

| Series, 2022 | RMSE persistence (kcfs) | RMSE ridge | RMSE anchored | RMSE raw | KGE persistence | KGE ridge | KGE raw |
|---|---|---|---|---|---|---|---|
| Tarbela outflow | 35.1 | 33.4 | 38.0 | 75.5 | 0.82 | 0.82 | 0.31 |
| Warsak outflow | 14.4 | 14.2 | 13.6 | 24.0 | 0.71 | 0.58 | −0.01 |
| Jinnah outflow | 37.3 | 27.8 | 37.2 | 85.1 | 0.82 | 0.85 | 0.36 |
| Chashma outflow | 52.7 | 39.0 | 52.3 | 90.4 | 0.81 | 0.81 | 0.35 |

(2025: raw GloFAS KGE is 0.60, 0.36, 0.64 and 0.55 at the same four series, against 0.78 to 0.90 for persistence.) The **raw GloFAS errors are 1.5 to 3 times those of persistence**, mostly from level bias and mis-sized peaks, not from timing: KGE correlation is moderate to high but beta and alpha are off.

**Peak ratio at the measured nodes** (`peak_ratio_measured_nodes.csv`; "near" = highest GloFAS value within ±2 days of the measured peak day)
| Series | Year | Measured peak (kcfs) | GloFAS near peak (kcfs) | Ratio near peak | Ratio over whole monsoon |
|---|---|---|---|---|---|
| Tarbela inflow | 2022 | 354 | 204 | 0.58 | 1.22 |
| Tarbela inflow | 2025 | 410 | 229 | 0.56 | 0.71 |
| Tarbela outflow | 2022 | 375 | 204 | 0.54 | 1.15 |
| Tarbela outflow | 2025 | 379 | 229 | 0.60 | 0.77 |
| Warsak outflow | 2022 | 133 | 35 | 0.26 | 0.26 |
| Warsak outflow | 2025 | 49 | 28 | 0.56 | 0.56 |
| Jinnah outflow | 2022 | 420 | 263 | 0.63 | 1.07 |
| Jinnah outflow | 2025 | 453 | 287 | 0.63 | 0.76 |
| Chashma outflow | 2022 | 516 | 269 | 0.52 | 0.87 |
| Chashma outflow | 2025 | 488 | 307 | 0.63 | 0.71 |
| Mangla inflow | 2022 | 73 | 29 | 0.40 | 0.47 |
| Mangla inflow | 2025 | 94 | 39 | 0.41 | 0.54 |

So at the six measured nodes GloFAS reaches **0.26 to 0.63 of the measured peak on the day of the peak**. Whole-monsoon ratios (0.26 to 1.22) are higher at Tarbela, Jinnah and Chashma in 2022 only because GloFAS peaks on another day, so a high ratio there is not a hit. Mangla outflow (peak 26k in 2022 and 10k in 2025 by release) is not comparable: GloFAS shows river flow while the series is a dam release.

**Unmeasured nodes, GloFAS monsoon peak against the FFC record** (`peak_glofas_unmeasured_nodes.csv`; this confirms E0)
| Node | 2022 GloFAS peak (kcfs) | 2025 GloFAS peak (kcfs) | FFC historic peak (kcfs) | 2025 share of record |
|---|---|---|---|---|
| Qadirabad (Chenab) | 67 | 150 | 1,078 (set 27 Aug 2025) | 0.14 |
| Marala (Chenab) | 68 | 138 | 1,100 | 0.13 |
| Panjnad | 154 | 416 | 803 | 0.52 |
| Nowshera | 56 | 46 | not published | n/a (FFC High is 140; E0 quotes about 336 observed in 2022) |
| Kotri | 1,001 | 607 | 981 | 0.62 (2022: 1.02, too high against about 626 observed) |

GloFAS misses the Chenab flood of 2025 (0.14 of the record at Qadirabad) and the 2022 Kabul-river flood (Nowshera), and overshoots at Kotri in 2022.

**Categorical scores** (`categorical_scores.csv`; outflow series, 2022 and 2025 and leads 1 to 3 pooled, matched within ±1 day, 4 series; hits / misses / false alarms)
| Category | Model | Hits | Misses | False alarms | POD | FAR | CSI |
|---|---|---|---|---|---|---|---|
| Low | persistence | 599 | 70 | 71 | 0.90 | 0.11 | 0.81 |
| Low | ridge | 587 | 82 | 54 | 0.88 | 0.08 | 0.81 |
| Low | legal ridge + GloFAS | 586 | 83 | 55 | 0.88 | 0.09 | 0.81 |
| Low | anchored (not as-of) | 581 | 88 | 87 | 0.87 | 0.13 | 0.77 |
| Low | bias-corrected (not as-of) | 288 | 381 | 220 | 0.43 | 0.43 | 0.32 |
| Low | raw (not as-of) | 284 | 385 | 249 | 0.42 | 0.47 | 0.31 |
| Low | legal bias-corrected lag 5 | 246 | 423 | 233 | 0.37 | 0.49 | 0.27 |
| Medium | persistence | 89 | 37 | 36 | 0.71 | 0.29 | 0.55 |
| Medium | ridge | 65 | 61 | 9 | 0.52 | 0.12 | 0.48 |
| Medium | anchored (not as-of) | 93 | 33 | 28 | 0.74 | 0.23 | 0.60 |
| Medium | raw, bias-corrected, legal lag 5 | 0 | 126 | 42, 18, 21 | 0.00 | 1.00 | 0.00 |

Only 126 observed Medium-or-above days (three series), and all but a few are in 2022 and 2025 at Chashma, Jinnah and Warsak; High and above has too few days to score (E0). The "anchored" Medium gain over persistence (0.60 against 0.55) is within noise at this count and is not a clear difference. The bias-corrected map never reaches the Medium threshold, because a line fitted in log space on mostly low flows shrinks peaks.

**Significance.** Intervals are block-bootstrap (10-day blocks) per series, monsoon, in `pnse_confidence_intervals.csv`. One exception: the not-as-of anchored variant beats persistence at **Warsak outflow** at leads 2 and 3 in both years (persistence-NSE +0.05 to +0.13, interval above zero in both; lead 1 not clear). That is an upper bound that uses GloFAS for the target day, and the legal ridge does not reproduce it (0.02 and 0.14 at lead 2). No other GloFAS variant has an interval above zero in both years at any series. Against the E1 ridge, the legal ridge with GloFAS inputs differs by at most 0.08 at any series and lead apart from Mangla outflow (up to 0.66 in 2025, where persistence-NSE is unstable); the differences are inside the intervals: no clear difference.

## 5. What this means next
- GloFAS reanalysis is not worth carrying as a headline predictor for 1 to 3 days at these nodes. The legal variant (lag 5 or more) is a stale, biased copy of what the measured upstream flows already give, and the not-as-of variants show that even perfect timing would not rescue it. A fair last test would be GloFAS **forecasts** (reforecasts), which were not available here (decision and licence still open, E11 in the plan).
- Anchoring helps nothing here, so the benefit of satellite or model flow estimates will have to come from **ungauged upstream nodes** (E3, E4), not from gauged nodes.
- Because GloFAS misses the 2022 and 2025 peaks at unmeasured nodes too, any plan that uses GloFAS as a stand-in for unmeasured upstream flow (E3 with GloFAS nodes) should keep its peak bias in mind.

**Caveats and data problems**
- Mangla outflow and Warsak are release or pass-through figures (E0), so scores there say little about hydrology. Report group medians with and without Mangla outflow.
- The bias line is fitted on 2.5 to 4 years of mostly non-monsoon data (training excludes the test year and 30 days either side), so the mapping is crude. A larger or flow-dependent mapping could do better but would not recover missing peaks.
- GloFAS has a hole on 31 Dec 2024 and the last days of the record (2026-11-22 onwards).
- Seven series, two test monsoons: treat sizes as indicative only.
