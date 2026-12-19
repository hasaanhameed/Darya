# S4: one seasonal-change column from seven GloFAS years

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question (pre-registered in `docs/PLAN_ROUND5.md`):** the only repeatable signal in Round 3 and 4 was the seasonal cycle at 14 days. Can one low-noise column, the typical change in log flow over the lead for that day of year learned from GloFAS 2015 to 2021, supply it without the ridge having to learn it from 2.5 gauge years?

**Setup:** Same frozen dataset, forward folds 2025 and 2026, leads 1, 2, 3, 7, 14. Variants (all the same ridge): `baseline`; `clim_glofas` (the GloFAS column); `clim_gauge` (same column from gauge years before the test year, 30-day purge); `placebo` (GloFAS column shifted 180 days); `calendar` (six harmonics).

Bar U: `clim_glofas` beats `baseline` in at least 2 of 6 cells (Tarbela inflow, Jinnah outflow, Chashma outflow × leads 7 and 14; 1 May to 30 September), interval above 0 and at least +0.05, in both years.

## Result: the bar is not met

| Variant | Headline cells passing (of 6) |
|---|---|
| clim_glofas (primary) | **0** |
| clim_gauge (C9) | 1 (Jinnah lead 14) |
| placebo (C10) | 0 |
| calendar (C2) | 0 |

`clim_glofas` minus `baseline`, headline cells, 2025 / 2026: between -0.04 and +0.04 everywhere (largest: Tarbela lead 14 +0.04 / -0.01; Chashma lead 14 +0.03 / -0.04; Jinnah lead 14 +0.02 / +0.03). The GloFAS seasonal curve gives nothing.

## What we found

1. **No result for the pre-registered idea.** H6 is not supported. The GloFAS seasonal-change curve does not transfer: it is no better than its placebo (shifted by half a year), which is also about zero.
2. **The gauge climatology does carry the signal at Jinnah lead 14.** `clim_gauge` minus `baseline` is +0.43 / +0.31 (intervals above 0 in both years; 0.225 and 0.003). Baseline pNSE there is only 0.09 / 0.12, so this takes the 14-day forecast from near persistence to about 0.5. Six free harmonics reach the same size (+0.32 / +0.45) but with an interval crossing 0 in 2025. At the other five headline cells `clim_gauge` is not reliably positive (Tarbela lead 7 and 14 negative in 2026, Chashma lead 14 interval crossing 0), so only one cell passes and Bar U (2 cells) is not met even for this control. It was a control, not the primary variant, so it is not credited.
3. **A caveat on `clim_gauge`.** For training rows the curve contains their own targets (a mild in-sample effect), so the fitted weight is optimistic, while the test rows are out of sample. The test scores are not affected, but the training weight may be too large.
4. **Not novel either way.** A seasonal climatology for a 14-day lead is a standard baseline. The Jinnah lead-14 gain says "seasonal shape matters there"; it does not say anything new about methods.

## Limits

- Two test years; one cell out of six passes for the control, which is within what a few passing cells could show by chance across many comparisons.
- GloFAS 2015 to 2021 may not share the gauge-measured seasonal shape at these nodes (E11: it has no skill against measured flow at short leads). That may be why its curve does nothing.
- The 180-day shift is one placebo; a different shift might behave differently.
