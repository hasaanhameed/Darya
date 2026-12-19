# R3: error correction with the ridge's latest known error

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** if the ridge's errors persist from day to day, adding `phi_h x` its newest known error should help. `phi_h` is fitted by least squares on all error pairs known at the issue time (from the test-year forecasts themselves; 2025's pairs are also used for 2026) and is 0 until 30 pairs exist. Control: the error from 30 days earlier. Same data, folds, Grid G and Bar U as R1. Files: `paired_differences.csv`, `verdict.csv`.

**Deviation from the plan:** the plan said to start `phi_h` from the training years' in-sample errors. In-sample errors of a fitted ridge are smaller and less persistent than real forecast errors, so `phi_h` was started from 0 and learned only from out-of-sample forecast errors. This was decided before the result was seen.

## Result: no cell passes

| Variant | Cells passing (of 12) | Clearly worse |
|---|---|---|
| error_corrected | 0 | 0 |
| error_corrected_lag30 (control) | 0 | 0 |

The correction moves the score by -0.18 to +0.09 with no consistent sign between years (Jinnah lead 7: +0.09 / +0.05 with intervals crossing 0; Jinnah lead 1: -0.05 / -0.12).

## What we found

The ridge's errors are not persistent enough for a linear correction to help: the ridge already uses the last three days of every gauge, so the newest known error mostly repeats information it has. This matches E7, where the state update of a twin faded within 2 to 4 days and never beat the ridge.
