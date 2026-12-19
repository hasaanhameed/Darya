# R5: nonlinear, data-efficient models (kernel ridge, nearest analogues)

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** some responses on a regulated river are nonlinear (spill, barrage gates). Can a smooth nonlinear model use them with only 2.5 years of data? Variants on the default ridge inputs: `kernel_ridge` (RBF kernel, penalty and width from a 4 × 4 grid chosen on earlier supplementary years) and `analogues` (mean change of the 10 nearest training days). Same data, folds, Grid G and Bar U as R1. Files: `paired_differences.csv` (all 7 series, May to September and all year), `verdict.csv`.

## Result: the bar is not met, but kernel ridge shows a consistent signal

| Variant | Cells passing (of 12) | Clearly worse |
|---|---|---|
| kernel_ridge | 1 (Chashma lead 1) | 0 |
| analogues | 1 (Jinnah lead 14) | 0 |

Kernel ridge minus ridge, 1 May to 30 September, 2025 / 2026 (95% interval low end in brackets):

| Series | Lead 1 | Lead 3 | Lead 7 | Lead 14 |
|---|---|---|---|---|
| Chashma | **+0.35 / +0.36** (0.28 / 0.27) | +0.03 / +0.02 | +0.09 / +0.07 | +0.09 / +0.07 |
| Jinnah | +0.21 / +0.19 (0.13 / -0.03) | +0.17 / +0.14 | +0.32 / +0.26 | +0.42 / +0.33 (0.24 / -0.04) |
| Tarbela inflow | -0.03 / +0.06 | -0.03 / +0.04 | +0.03 / +0.08 | -0.04 / -0.06 |

## What we found

1. **No pre-registered result** (1 cell of the required 2).
2. **Exploratory, not credited: kernel ridge is consistently better on the regulated main stem.** All 8 Jinnah and Chashma cells are positive in both years. Jinnah's 2026 intervals cross 0 (2026 is noisier there). Outside Grid G, **Tarbela outflow** also gains at leads 3, 7 and 14 with intervals above 0 in both years (May to September: +0.09 / +0.12, +0.24 / +0.35, +0.20 / +0.33). These are regulated flows, where nonlinear behaviour (spill and gate operation) is expected.
3. **Kernel ridge is unsafe at Mangla.** Mangla's releases were nearly flat in 2025, so any wrong move is very costly: Mangla inflow lead 3 (2025) -2.6, Mangla outflow lead 14 (2025) -5.6.
4. Analogues are much noisier (Chashma lead 7 in 2026: -0.64).

Because these cells were found after looking at 2025 and 2026, they are tested again in **R5C** on years not used in Rounds 3 to 6 (see `docs/PLAN_ROUND6.md`, amendment 1).
