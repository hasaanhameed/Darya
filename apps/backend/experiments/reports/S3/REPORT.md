# S3: a ridge pulled toward a GloFAS-trained prior

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question (pre-registered in `docs/PLAN_ROUND4.md`):** the gauge record is short (from July 2022). Can seven extra years of dynamics from the GloFAS reanalysis (2015 to 2021, all before any gauge year) give the gauge ridge a useful starting point, especially at lead 3 and lead 14?

**Setup:** Same frozen dataset, forward folds 2025 and 2026, leads 1, 2, 3, 7, 14. The prior is a ridge fitted on GloFAS 2015 to 2021 with the same input columns as the gauge table (own lags, measured-upstream lags, day of year); dam columns get prior weight 0. The gauge ridge penalises distance from the prior instead of from zero. Variants: `baseline`, `prior`, `prior_calendar_only`, `prior_dynamics_only`, `prior_only`, and `calendar` (from S1).

Bar U: `prior` beats `baseline` in at least 2 of 6 headline cells (Tarbela inflow, Jinnah outflow, Chashma outflow × leads 3 and 14; 1 May to 30 September), 95% interval above 0 and at least +0.05, in both years.

## Result: the bar is not met, and the prior was effectively zero

| Variant | Headline cells passing (of 6) |
|---|---|
| prior | **0** |
| prior_dynamics_only | 0 |
| prior_only | 0 |
| calendar (C2) | 0 |
| prior_calendar_only (C7) | 1 (Chashma lead 3, +0.15 in both years) |

`prior` minus `baseline` is 0.000 (to three decimals) at Tarbela and Chashma at every lead, and at most +0.015 at Jinnah. No short-lead damage was found.

**Why it is zero.** The prior's own penalty is chosen on GloFAS 2021, fitted on 2015 to 2020. For all six headline series and leads, the **largest** penalty on the grid wins (1e5), and the squared error falls steadily from 1 to 1e5 (for example Jinnah lead 3: 164, 217, 119, 19, 7.1, 4.8). So the GloFAS ridge learned from 2015 to 2020 predicts GloFAS 2021 changes **worse than a constant**. The fitted weights are about 1e-4, so the prior pulls the gauge ridge toward zero, which is the same as the plain ridge.

This agrees with E11 (GloFAS has no skill against measured flow at 1 to 3 days): it now also says GloFAS has **no learnable day-to-day dynamics even against itself** at these nodes in this feature set. The reanalysis is a smooth model product, not a flow record with a transferable response to its own lags.

## What we found

1. **No result.** H4 and H5 are not supported; Bar N was never reachable.
2. **The only cell that passes is a calendar effect.** `prior_calendar_only` passes at Chashma lead 3 (+0.15 / +0.15, interval above 0). The prior-from-day-of-year columns alone behave like extra seasonal columns. The full `prior` does not show this, because its fit was shrunk to zero. A gain that depends on which columns the prior includes, and not on the GloFAS dynamics, fits S1's finding: the seasonal shape matters at long leads and the ridge estimates it badly from 2.5 years.
3. **Across Round 3 and 4 the one repeatable signal is the seasonal cycle at 14 days**, mostly at Jinnah and Chashma: `calendar` gave +0.32/+0.45 at Jinnah lead 14 and +0.19/+0.18 at Chashma lead 14 in S1 (and +0.32/+0.45, +0.19/+0.18 here, same runs by construction), with an interval above 0 in only one of two years.

## Limits

- The penalty grid stops at 1e5, and the winner is the grid edge. A larger grid would only move the prior closer to 0 and cannot change the verdict, but it is a boundary.
- The prior uses raw GloFAS flow converted to cfs (ADR-034 boundary). A prior fitted to a different transform (anomalies from a day-of-year mean) might behave differently; that was not pre-registered, so it is not claimed.
- The 2021 validation year is one year; the pattern is the same at all six series, so it is not noise in one year.
