# N6: end-to-end backtest of the candidate system, replayed in real time

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question:** If the candidate dashboard system had been running through 2025 and 2026, how good would its forecasts, intervals and flood-category probabilities have been, and does fill-first keep it useful when upstream gauges go dark?

**Setup:** Frozen dataset `observations_4950843294d9`. Test years 2025 and 2026, all 7 series, leads 1 to 3. Every number is forward in time: the model, its ridge penalty and its error spread come only from years before the test year (30-day purge, N3 protocol). The 80% and 95% intervals are monsoon (July to September) target days.
- **System:** peak-weighted ridge. The predictive distribution is the point forecast plus the quantiles of that model's own earlier out-of-sample log errors (monsoon errors for monsoon days). AgACI then adapts the 80% and 95% intervals day by day. FFC category probabilities come from the same quantiles.
- **Persistence + spread:** last known flow plus the quantiles of persistence's own earlier log errors. This is the reference for the skill scores. It is calibrated the same way, so it is not a weak baseline.
- **Plain ridge + AgACI:** the same recipe with ordinary ridge (ablation).
- **Without AgACI:** the system's own quantile intervals.
- **Dark-gauge stress (Jinnah and Chashma):** Tarbela dark, and all measured upstream gauges dark, for the whole test year. "Plain" lets the hidden inputs fall to the training mean. "Fill-first" first estimates them from the gauges that remain (N6 uses it around the peak-weighted ridge; code change in `outage.py`).

All intervals are 95% block-bootstrap intervals (10-day blocks, 1000 resamples). A skill result counts as real only when the interval excludes "no difference" in **both** 2025 and 2026.

Files: `probabilistic_skill.csv`, `coverage.csv`, `point_scores_by_group.csv`, `point_paired_differences.csv`, `dark_gauge_scores.csv`, `dark_gauge_paired_differences.csv`.

## Result 1: probabilistic skill against persistence + spread

Ratio of the system's score to the reference score (below 1 is better), all series pooled, monsoon.

| Score | 2025 | 2026 |
|---|---|---|
| CRPS | 0.906 (0.878 to 0.935) | 0.896 (0.875 to 0.919) |
| Ranked probability score (FFC categories) | 0.897 (0.854 to 0.929) | 0.884 (0.826 to 0.934) |
| Brier, at or above Low | 0.936 (0.885 to 0.973) | 0.885 (0.822 to 0.942) |
| Brier, at or above Medium | 0.818 (0.736 to 0.887) | 0.879 (0.776 to 0.943) |

Every interval is below 1 in both years. The system is about 10% better than a calibrated persistence forecast on distribution quality and on category probabilities. Against plain ridge with the same recipe the system is also better in both years (CRPS 0.971 and 0.964, both intervals below 1), but the margin is small (3 to 4%). Skill depends only on the quantiles, so AgACI does not change these numbers.

## Result 2: coverage of the intervals

| 80% interval | 2025 | 2026 |
|---|---|---|
| System (AgACI), all days | 0.79 (0.71 to 0.88) | 0.74 (0.66 to 0.80) |
| System, days observed at or above Low | 0.62 (0.52 to 0.74) | 0.55 (0.39 to 0.69) |
| Without AgACI, all days | 0.71 | 0.80 |
| Persistence + spread + AgACI, all days | 0.81 | 0.76 |

| 95% interval | 2025 | 2026 |
|---|---|---|
| System (AgACI), all days | 0.93 | 0.92 |
| System, days observed at or above Low | 0.90 | 0.87 |

- The 80% intervals are close to nominal on average in 2025 and a little low in 2026.
- On flood-level days (observed at or above FFC Low) they are clearly too narrow in both years: the interval excludes 0.80 in both. This is the same failure E6 and N5 found, and it is still there in a real-time replay.
- AgACI helped a lot in 2025 (0.71 to 0.79) but not in 2026 (0.80 to 0.74). It is a safety net that reacts after misses, not a fix for a spread that is too narrow on high flows.
- The calibrated persistence reference has similar coverage. Intervals are not where the model beats persistence; the sharper centre is.

## Result 3: point forecasts (persistence-NSE, monsoon)

Group means over series. Above 0 beats persistence.

| Group | Year | Lead 1 | Lead 2 | Lead 3 |
|---|---|---|---|---|
| Boundary inflow | 2025 | 0.08 | 0.12 | 0.17 |
| Boundary inflow | 2026 | 0.14 | 0.18 | 0.20 |
| Headwater outflow | 2025 | -0.01 | -0.42 | -0.79 |
| Headwater outflow | 2026 | 0.03 | 0.09 | 0.14 |
| Main stem | 2025 | 0.10 | 0.23 | 0.19 |
| Main stem | 2026 | 0.15 | 0.25 | 0.22 |

Per series, lead and year, peak-weighted ridge is clearly better than persistence in 5 of 6 (2025) and 6 of 6 (2026) boundary-inflow cells and 3 of 6 main-stem cells in each year, and never clearly worse there. In headwater outflow it is clearly better in 3 of 9 cells in 2025 (all Tarbela outflow) and 4 of 9 in 2026, and clearly worse in 3 of 9 in 2025, all of them Mangla outflow (leads 1 to 3, up to -2.6 at lead 3). Mangla releases are decided by people, not by upstream flow; this is the N4 problem.

Peak-weighted ridge against plain ridge is not a clear win. Main stem is better in 2 of 6 cells per year and never worse. Headwater is worse in 4 of 9 cells in 2025 and 1 of 9 in 2026. The forward-in-time data do not support using the peak weighting everywhere.

## Result 4: dark gauges at Jinnah and Chashma (point forecasts)

Jinnah barely changes in any scenario, because its forecast is already close to persistence (pNSE about -0.01 to -0.03). The effect is at Chashma.

| Chashma, pNSE (leads 1 / 2 / 3) | All gauges | Tarbela dark, plain | Tarbela dark, fill-first | All upstream dark, plain | All upstream dark, fill-first |
|---|---|---|---|---|---|
| 2025 | 0.22 / 0.48 / 0.40 | -0.01 / -0.50 / -0.47 | 0.14 / 0.23 / 0.21 | -0.12 / -0.05 / 0.14 | 0.06 / 0.11 / 0.16 |
| 2026 | 0.32 / 0.52 / 0.46 | -0.35 / -1.90 / -1.84 | 0.18 / 0.20 / 0.22 | -0.47 / -1.10 / -0.56 | 0.12 / 0.15 / 0.21 |

- Losing Tarbela with no fix makes the Chashma forecast clearly worse than persistence (mean loss against all gauges: -0.70 in 2025, -1.80 in 2026; clearly worse at all three leads in both years).
- Fill-first removes most of that: the gain over plain is +0.52 (2025) and +1.56 (2026). It is clearly positive at all 3 leads in 2026 and 2 of 3 in 2025.
- With fill-first the forecast still beats persistence in all six lead and year cells under Tarbela dark and in all six cells under all upstream dark. It does not return to the all-gauges score: it stays clearly worse than all gauges in every cell.
- With all upstream gauges dark, fill-first beats plain by +0.12 in 2025 (not clearly, 0 of 3) and +0.87 in 2026 (clearly, 3 of 3).

## What we found

1. The system adds real value over a calibrated persistence forecast on distribution quality and on Low and Medium category probabilities, in both years. About 10% on CRPS and RPS, 6 to 18% on the Brier scores.
2. The interval problem is not solved. On flood-level days the 80% interval covers about 55 to 62%. Intervals should not be shown as "80%" for high flows without saying so.
3. Peak weighting is not a forward-in-time improvement over plain ridge for headwaters. Mangla outflow is worse than persistence in 2025.
4. Fill-first is a clear and useful fallback at Chashma when Tarbela data are missing. It is the strongest finding of this run for the product.

## Limits

- Two test years, both with one monsoon each. The error spread is learned from only two or three earlier years (2022 has no earlier year and 2023 has half a year of training), so the spread is noisy at the extreme quantiles.
- Dark gauges are a stress test: a whole-year outage replayed with known data, not real outages. Only Jinnah and Chashma have measured upstream gauges.
- Category thresholds exist for outflow series only, so category skill covers 4 of 7 series. Medium or higher events are few.
- AgACI restarts for each test year and each series and lead, so it has no memory of the previous year.
- The E6 CMAL network was not rerun forward in time; E6 results are cross-validated and are not comparable to these numbers.
