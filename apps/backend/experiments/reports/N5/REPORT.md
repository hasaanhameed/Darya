# N5: flow-dependent (heteroscedastic) prediction intervals

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question:** E6 found that the CMAL + AgACI intervals under-cover on high flows (80% intervals cover 74% and 70% of days at or above FFC Low). Does making the interval width depend on the flow level fix it?

**Setup:** No new network was trained. The base distribution is the stored E6 CMAL seed-ensemble (`cmal_ens`, 25,909 forecasts, all 7 series, leads 1 to 3, folds 2022 to 2026). Dataset `observations_4950843294d9.csv` (sha256 `4950843294d9d6d6...`). Monsoon days (Jul to Sep), per fold year, never pooled across years. Arms (80% and 95% intervals, on log1p flow):
- `raw`: the CMAL interval.
- `agaci`: AgACI around it (E6 headline; reproduces the E6 numbers: 74% / 70% at observed Low+).
- `scaled`: the interval stretched by a multiplier that is a straight line in the standardised log of the last known flow. It is fitted per series, lead and level by quantile regression of the normalised residual on other years' forecasts (30-day purge). Uses only what is known at issue time.
- `scaled_agaci`: AgACI on top of `scaled`.
- `regime_agaci`: AgACI run separately for days with a high last known flow (above the 80th percentile of the other years) and for the others.
- `scaled_forward`, `scaled_forward_agaci`: the multiplier fitted on earlier years only.

Coverage subsets: all days; observed flow at or above FFC Low or Medium (as in E6; defined by the outcome, so it is not known at issue time); last known flow at or above Low, or in the top 20% of the series (known at issue time). 95% intervals are block bootstrap (10-day blocks, 1000 resamples). Paired differences use the same forecasts as AgACI. Code `app/forecast/flow_scaled_interval.py`, `scripts/run_experiment_n5.py`, config `experiments/configs/N5.toml` (60 s, checkpoints in `experiments/runs/N5/`).

## Result: coverage of the 80% interval

| Subset | Year | n | raw | AgACI | scaled | scaled + AgACI | regime AgACI |
|---|---|---|---|---|---|---|---|
| all days | 2022 | 1836 | 0.77 | 0.80 | 0.76 | 0.80 | 0.79 |
| all days | 2025 | 1932 | 0.75 | 0.81 | 0.73 | 0.81 | 0.77 |
| observed at or above Low | 2022 | 255 | 0.61 | 0.74 | 0.59 | 0.74 | 0.69 |
| observed at or above Low | 2025 | 381 | 0.64 | 0.70 | 0.61 | 0.72 | 0.75 |
| last known flow top 20% | 2022 | 683 | 0.71 | 0.77 | 0.69 | 0.76 | 0.75 |
| last known flow top 20% | 2025 | 931 | 0.69 | 0.75 | 0.67 | 0.76 | 0.75 |

Paired coverage change against AgACI, observed at or above Low, with 95% interval (`coverage_gain_vs_agaci.csv`):

| Arm | 2022 | 2025 | Width vs AgACI (2022 / 2025) |
|---|---|---|---|
| scaled | -0.145 (-0.238, -0.059) | -0.094 (-0.196, -0.005) | 0.70 / 0.84 |
| scaled + AgACI | +0.004 (-0.010, +0.043) | +0.013 (+0.003, +0.027) | 0.98 / 1.02 |
| regime AgACI | -0.047 (-0.076, -0.024) | +0.042 (+0.013, +0.077) | 0.98 / 1.20 |
| scaled, forward | -0.125 (-0.207, -0.068) | -0.031 (-0.111, +0.045) | 0.73 / 0.93 |
| scaled + AgACI, forward | 0.000 | +0.018 (+0.006, +0.032) | 1.00 / 1.02 |

The 95% intervals tell the same story (`coverage_by_arm.csv`): AgACI covers 90% and 93% at observed Low+, and no arm is clearly better.

## What we found

- **The flow level at issue time does not tell us how wide the interval should be.** The fitted multiplier is flat: mean slope -0.01 (80% level) and -0.07 (95%) per standard deviation of flow, mean intercept 1.0 (`multiplier_coefficients_summary.csv`). The straight-line multiplier is therefore close to 1, and where it is not, it is noise.
- **The stretched interval alone is worse, not better.** `scaled` covers less than the raw CMAL (59% against 61% in 2022 and 61% against 64% in 2025 at Low+) and its change against AgACI is negative in both years with intervals below zero. The forward version is no better.
- **Adding AgACI removes any difference.** `scaled + AgACI` equals AgACI to within 1.3 points everywhere. The only interval that excludes zero in both years is 2025 at Low+ and it is +1.3 points with 2% wider intervals; in 2022 it is not distinguishable from zero. By the both-years rule this is **not a significant improvement**.
- **A regime split of AgACI fails the both-years rule.** It improves Low+ coverage in 2025 (+4.2 points, interval excludes 0, but intervals are 20% wider) and hurts it in 2022 (-4.7 points, interval excludes 0). The high-flow regime starts each year with no scores, so it adapts too late in a short season.
- **So what is left of the under-coverage?** AgACI already recovers most of it (from 61% / 64% to 74% / 70% at Low+), and the remaining gap to 80% is not explained by flow level at issue time. A plausible reading (not tested here): days with high observed flow are exactly the days when the model failed to see the rise coming, which is a shortfall of the point forecast and its information, not of the interval width.
- **No arm is a sharper interval for the same coverage.** The mean log interval score is the same within noise for AgACI and scaled + AgACI (`coverage_by_arm.csv`).

## What this means

For the dashboard, keep CMAL + AgACI (ADR-046) and do not add a flow-level scale head or a regime split: neither earns its complexity on this record. The honest statement to show users remains that high-flow days are covered less often than nominal (about 70% to 74% for an 80% interval) and that High category and above cannot be tested.

## Limits

- The multiplier is a straight line in flow level. A richer form (for example the recent change, season or the upstream flows) was not tried; the finding is about flow level only.
- A CMAL head trained with flow-level inputs in the loss was not run (no new network was trained). The stored head already sees the flows through the recurrent network, so a gain from that route is possible but is not what this experiment tested.
- The Low+ and Medium+ sets are few events inside a handful of flood waves (54 and 72 forecasts at Medium+). Intervals are wide and only large effects would show.
- The other-year forecasts that fit the multiplier come from CMAL folds that had already seen the test year (cross-validation, ADR-033). The forward arms avoid this for the multiplier; the base CMAL forecasts are still cross-validated.
- Nothing at High category is evaluated (5 days in the record).
