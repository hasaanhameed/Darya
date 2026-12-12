# E6: Probabilistic forecasts and conformal coverage

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Nothing here is a warning.*

## 1. Answer
We asked whether Darya can give honest uncertainty ranges (80% and 95% intervals, and chances of reaching a flood category) 1 to 3 days ahead, and whether they hold when flows are high.

- **The raw probabilistic network (CMAL head on the E2 hybrid) is well calibrated on average, but too narrow when it matters.** On all monsoon days its 80% / 95% intervals cover 75% / 93% (2022) and 76% / 95% (2025). On days when the observed flow was at or above FFC Low they cover only 61% / 86% (2022, n = 255 forecasts) and 64% / 92% (2025, n = 381); at or above FFC Medium, 37% / 67% (2022, n = 54) and 51% / 89% (2025, n = 72).
- **Adaptive conformal inference (AgACI) helps, but does not fully fix it.** Wrapped around the same CMAL quantiles it lifts the 80% coverage at Low and above to 74% (2022) and 70% (2025), and at Medium and above to 56% and 62%; the 95% interval reaches 90% / 93% at Low+ and 81% / 93% at Medium+. Overall coverage stays close to nominal (81% / 79% for 80%; 94% / 95% for 95%). The price is wider intervals (mean width +30% in 2022 and +15% in 2025 on all days; +36% and +11% at Low+).
- **A frozen calibration set does worse than adaptive updating, as Auer 2024 found.** Split conformal on a frozen calibration monsoon (the monsoon of the nearest other year) gave 80% coverage of 26% (2022) and 51% (2025) at Medium+, and 54% / 64% at Low+; for quantile regression with frozen conformalised quantile regression (CQR) the same numbers are 30% / 47% (Medium+) and 52% / 66% (Low+). It also lost coverage on 2022 overall (CQR 68%, CMAL 71% at 80%).
- **Deep ensembles and MC dropout, as usually built, are useless as uncertainty ranges here.** Their spread only measures disagreement between members or dropout draws, which is tiny (their 80% interval covers 1-6% of days) and their category probabilities are worse than the reference (negative Brier skill at Low). Only after an adaptive conformal wrapper do they reach near-nominal overall coverage, and then they are no better than the CMAL.
- **Probabilities of flood categories** (outflow series): CMAL beats the reference ("persistence with the climatological spread of changes") by a small margin: Brier skill at Low 0.11 / 0.11, at Medium 0.16 / 0.33 (2022 / 2025); ranked probability score skill 0.14 / 0.18. CMAL is slightly better than LightGBM quantile regression (0.09 / 0.14 for the RPS).
- **CRPS skill against that reference** (monsoon): main stem +0.21 to +0.26 (all leads, both years); boundary inflows +0.05 to +0.14; headwater dam outflows about 0 in 2022 and negative (-0.10 to -0.13) in 2025, because the Mangla release was held constant and the reference spread (training-year changes) fits it better.
- **Coverage at and above High is not reported.** There are only 5 distinct High days in the whole record (Chashma and Warsak in 2022, 15 forecasts over three leads) and none in 2025, so no coverage figure at High+ is meaningful. We report Low+ and Medium+ instead and say below how few events these are.

How sure: very little for the Medium+ numbers. 54 and 72 forecasts (3 leads of about 20 days, all inside a few flood waves, strongly correlated) mean that the 95% block-bootstrap intervals are very wide (for example CMAL AgACI, 80% interval at Medium+, 2022: 0.56 with interval 0.33-1.00; 2025: 0.62 with 0.33-0.72). The statement "ACI improves coverage at Low+ over the raw model in both years" is consistent (+13 and +6 points) but the intervals overlap, so under the plan's rule this is **"no clear difference"** as a significance claim. The much larger failure of the frozen calibration at Medium+ in 2022 (26% against 56%) is the clearest result, and is supported by 2022 all-days (71% against 81%). Supplementary years do not contradict this but are thin (see section 4).

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv` (sha256 first 12 chars `4950843294d9`), the frozen set of E0-E2 |
| Config / code | `experiments/configs/E6.toml`; `app/forecast/{cmal_model,conformal,probabilistic_scores,probabilistic_forecast,probabilistic_evaluation,probabilistic_experiment,probabilistic_reporting,quantile_baseline}.py`; `scripts/run_experiment_e6.py`. Tests: `tests/forecast/test_{cmal_model,conformal,probabilistic_scores}.py` |
| Folds | hold out one calendar year with a 30-day purge: 2022 and 2025 (primary), 2023, 2024, 2026 (supplementary). Reported by year, never pooled across years |
| Targets | the 7 series of E1/E2; leads 1, 2, 3 (days T, T+1, T+2); flows in cfs; log1p scale inside the models |
| CMAL | the E2 hybrid (E1 ridge forecast of the log change added to every component location, GRU hidden 16, dropout 0.3, weight decay 1e-3, lr 2e-3), heads output 3 asymmetric Laplace components per lead (location, scale, asymmetry, weight), trained by negative log-likelihood on the standardised log change. Epoch count 38, chosen on validation NLL of the supplementary years 2023/2024/2026 only (curve in `cmal_validation_curve.csv`; it was still improving slowly at the 40-epoch limit) |
| `cmal_ens` | equal mixture of the 5 seeds (the CMAL deep ensemble); quantiles by numerical inversion of the mixture CDF |
| Baselines | `deep_ensemble`: 5 seeds of the E2 hybrid trained by squared error, Gaussian with the members' mean and spread. `mc_dropout`: the same nets with dropout on at test time, 50 draws, empirical quantiles (5 seeds). `quantile_regression`: LightGBM quantile objective on the E1 features at 13 levels (interpolated to 27), `_cqr_frozen` adds split-conformal widening with a **frozen calibration set = July-September of the other year nearest the test year** (2022 uses 2023, 2023 uses 2022, 2024 uses 2023, 2025 uses 2024, 2026 uses 2025; that block plus 30 days either side is kept out of the quantile model's fit). `cmal_ens_frozen_split` does the same with out-of-fold CMAL forecasts of the calibration year. Reference: `persistence_climatological_spread` = last known flow with the training years' distribution of log changes |
| Conformal | intervals at levels (0.1, 0.9) and (0.025, 0.975); score = how far the observation falls outside the base interval (log1p scale). ACI (Gibbs and Candes 2021) per fold, series, lead and nominal level, step sizes 0.005, 0.01, 0.02, 0.05, score window 90, no widening before 10 known scores. AgACI mixes the four step sizes with exponentially weighted pinball losses (forgetting 0.97, rate 10). No step size was tuned on a test year. **No-leakage rule:** the issue on day T learns only from forecasts whose target day is at most T-1 (unit test `test_aci_never_uses_an_observation_that_was_not_yet_known`). It learns from the intervals as they were issued |
| Seeds | 0-4 for CMAL, deep ensemble and MC dropout; scores of seed models are means over seeds; `cmal_ens`, `deep_ensemble` and the reference are single forecasts |
| Compute | 2419 s with 3 worker processes (epoch selection 178 s, 50 network trainings, 35 quantile-regression jobs, conformal and scoring about 250 s) |
| Command | `python -m scripts.run_experiment_e6` from `apps/backend` |

Metrics: CRPS from 27 quantile levels (0.001 to 0.999, trapezoid; the outer 0.1% tails are ignored); CRPS skill = 1 - CRPS / CRPS of the reference, per series, then the mean over the series of a group; PIT with the outer tails randomised; coverage and mean width of 80% / 95% intervals; Brier scores of P(flow >= FFC category) and the ranked probability score over the 6 categories, from the same quantiles (thresholds from the FFC table, outflow series only, so inflow series have no category scores). The category probabilities use the unwrapped distribution (conformal wrappers change only the intervals). Intervals of conformal models are not part of the CRPS.

## 3. Figures
Coverage on all days and on days at or above FFC Low and Medium (outflow series pooled, monsoon; whiskers are 10-day block-bootstrap intervals, n at the foot of the bars):

![Coverage](coverage_by_flow_level.png)

Rolling coverage of the 80% interval at Jinnah and Chashma: the frozen calibration falls under 50% in 2022 while the adaptive version recovers:

![Rolling](rolling_coverage_80.png)

Intervals around the forecasts (lead 2, AgACI):

![Hydrographs](hydrographs_intervals.png)

PIT histograms (flat = calibrated; U shape = too narrow):

![PIT](pit_histograms.png)

Reliability of P(flow >= FFC Low) and P(flow >= FFC Medium), 2022 and 2025 pooled:

![Reliability](reliability_diagram.png)

CRPS skill against persistence with climatological spread:

![CRPSS](crpss_vs_lead.png)

Point forecast skill (median of `cmal_ens` against E1 ridge; the median ties ridge, so the probabilistic head costs nothing):

![Point skill](point_skill_vs_lead.png)

The plan's performance diagram and bar-of-differences are not drawn: they are for point forecasts and E1/E2 already contain them.

## 4. Tables
All numbers are in the CSV files of this folder; counts are always shown. Coverage of 80% / 95% intervals, outflow series pooled over leads and series, monsoon, share of forecasts inside the interval (mean width in thousand cfs for the 80% interval in brackets). n is the number of forecasts (one per series, lead and day).

**2022** (n all = 1314, Low+ = 255, Medium+ = 54)

| Model | 80%: all | 80%: Low+ | 80%: Medium+ | 95%: all | 95%: Low+ | 95%: Medium+ |
|---|---|---|---|---|---|---|
| persistence + climatological spread | 0.75 (44) | 0.58 (72) | 0.35 (80) | 0.96 | 0.91 | 0.74 |
| quantile regression | 0.71 (35) | 0.56 (72) | 0.35 (93) | 0.89 | 0.78 | 0.54 |
| quantile regression + frozen CQR | 0.68 (34) | 0.52 (68) | 0.30 (86) | 0.82 | 0.66 | 0.50 |
| quantile regression + AgACI | 0.81 (54) | 0.76 (110) | 0.59 (141) | 0.93 | 0.91 | 0.81 |
| MC dropout (raw) | 0.03 (1) | 0.02 | 0.01 | 0.04 | 0.02 | 0.01 |
| deep ensemble (raw) | 0.06 (1) | 0.01 | 0.02 | 0.08 | 0.03 | 0.02 |
| CMAL (5-seed mixture) | 0.75 (37) | 0.61 (66) | 0.37 (76) | 0.93 | 0.86 | 0.67 |
| CMAL + frozen split conformal | 0.71 (30) | 0.54 (52) | 0.26 (58) | 0.85 | 0.73 | 0.43 |
| CMAL + AgACI | 0.81 (48) | 0.74 (90) | 0.56 (111) | 0.94 | 0.90 | 0.81 |

**2025** (n all = 1380, Low+ = 381, Medium+ = 72)

| Model | 80%: all | 80%: Low+ | 80%: Medium+ | 95%: all | 95%: Low+ | 95%: Medium+ |
|---|---|---|---|---|---|---|
| persistence + climatological spread | 0.77 (53) | 0.63 (98) | 0.61 (117) | 0.96 | 0.93 | 0.90 |
| quantile regression | 0.69 (48) | 0.61 (97) | 0.46 (132) | 0.90 | 0.83 | 0.71 |
| quantile regression + frozen CQR | 0.74 (54) | 0.66 (106) | 0.47 (142) | 0.96 | 0.90 | 0.86 |
| quantile regression + AgACI | 0.80 (60) | 0.70 (115) | 0.60 (158) | 0.96 | 0.91 | 0.88 |
| MC dropout (raw) | 0.01 (1) | 0.01 | 0.00 | 0.02 | 0.02 | 0.00 |
| deep ensemble (raw) | 0.03 (2) | 0.03 | 0.01 | 0.05 | 0.04 | 0.03 |
| CMAL (5-seed mixture) | 0.76 (47) | 0.64 (89) | 0.51 (101) | 0.95 | 0.92 | 0.89 |
| CMAL + frozen split conformal | 0.78 (46) | 0.64 (87) | 0.51 (99) | 0.94 | 0.89 | 0.85 |
| CMAL + AgACI | 0.79 (54) | 0.70 (99) | 0.62 (120) | 0.95 | 0.93 | 0.93 |

The reference (persistence with climatological spread) has similar or sometimes better event coverage than the models, but with much wider intervals at 95% (123 thousand cfs against 91 on all days in 2025): it is wide everywhere and sharp nowhere. Wrapped MC dropout and deep ensemble (`*_agaci`, in `coverage_pooled.csv`) reach 75-77% (80%) on all days. Step sizes: a larger ACI step (0.05) gives higher event coverage (0.77 / 0.76 at Low+ in 2022 / 2025) at about +15-20% width; 0.005 is the least adaptive.

**Supplementary years, 80% interval, outflow series, monsoon (all days; Low+ and Medium+ where they exist)**: 2023 has no event days. 2024 (n = 1355 / 306 / 30): CMAL 0.80 / 0.86 / 0.97, CMAL AgACI 0.81 / 0.80 / 0.93, frozen CMAL 0.76 / 0.79 / 0.93. 2026 (n = 1265 / 262 / 12): CMAL 0.82 / 0.79 / 0.42, AgACI 0.77 / 0.65 / 0.33, frozen 0.85 / 0.88 / 0.50, CQR frozen 0.86 / 0.90 / 0.92. So in 2024 and 2026 AgACI is not better than the frozen calibration and sometimes worse: the frozen set can look good when the calibration year is similar to the test year, and ACI's advantage in 2022 may come from a regime change that the frozen year (2023) did not share.

**Category probabilities** (`category_brier_scores.csv`, `ranked_probability_score.csv`; monsoon, outflow series, skill against the reference): Brier skill at Low 0.11 / 0.11 (2022 / 2025, n = 255 / 381 event forecasts), Medium 0.16 / 0.33 (n = 54 / 72), High 0.23 (2022, 15 event forecasts = 5 distinct days) and no events in 2025. RPS skill 0.14 / 0.18. Deep ensemble and MC dropout have negative skill at Low (-0.18 to -0.26) and RPS skill about -0.1 to -0.16.

## 5. What this means for the next experiment, surprises and data problems
- **For the risk layer:** show the AgACI intervals, but do not describe them as 80% or 95% guarantees at flood levels: they under-cover on days at or above Low (about 70-74% for the 80% interval) and the evidence at Medium is a few waves. The honest wording is "usually covers, less often in high flows".
- **Why coverage drops in floods:** the network predicts the next change from the last known flow and ridge, and its error spread is learned mostly from low and medium flows. The spread should scale with the flow level (and with the change in the last day); a heteroscedastic input (log flow level, recent change) in the scale head is the obvious next test (in E6 follow-up or E9, extreme-aware training).
- **Frozen calibration is not safe** with only 1 to 3 usable calibration years (2020 and 2021 do not exist). Any operational use needs the adaptive update, with a daily refresh as observations arrive.
- **Mangla outflow** (constant releases) is a point mass: a continuous mixture cannot represent "stays exactly the same"; the CMAL scale floor and persistence-based reference both struggle there (headwater CRPS skill -0.10 in 2025).
- **Data problems:** event counts are tiny: only 5 High days exist (2022), a handful of Medium+ waves, and 2023 has no Low+ days at the six measured outflow series. Pooling the three leads and series does not add independent information. Block-bootstrap intervals of whole days are crude at this size and sometimes touch 1.0.
- **Not done / caveats:** (1) no coverage figure at High+; (2) the ridge offsets of training rows are fitted in-sample (as in E2), which slightly flatters the spread the network learns, and the CMAL epoch count at the 40-epoch limit may be a little short; (3) the frozen calibration for CMAL uses out-of-fold forecasts of another year, whose fold included the test year in training, so the frozen scores carry mild information from the test year (this favours the frozen method); (4) the deep-ensemble and MC-dropout baselines carry only model spread, not observation noise, which is how they are usually defined but why they look so poor: an additive noise term fitted on validation data would be a fairer baseline; (5) the 2020-2021 calibration monsoons of the plan do not exist, so the nearest training year is used; (6) the plan's headline "coverage at and above High" cannot be estimated.
