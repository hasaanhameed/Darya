# R4: transfer across series (pooled ridge)

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** with about 2.5 years per series, can the 7 series learn from each other? All series get the same scale-free inputs (own lags and the summed measured upstream flow taken relative to the last known log flow, the companion inflow or outflow likewise, the dam level as a z-score per series, day of year). Variants: `pooled` (one ridge on all series' rows plus series intercepts); `partial_pooling` (each series' ridge pulled toward the pooled weights); control `own_shared_inputs` (each series on the same inputs, no pooling). Same data, folds, Grid G and Bar U as R1. Files: `paired_differences.csv`, `verdict.csv`.

## Result: the bar is not met

| Variant | Cells passing (of 12) | Clearly worse |
|---|---|---|
| pooled | 1 (Chashma lead 1) | 3 (Tarbela inflow leads 1, 7, 14) |
| partial_pooling | 1 (Chashma lead 1) | 0 |
| own_shared_inputs (control) | 1 (Chashma lead 1) | 0 |

Selected differences against the default ridge (2025 / 2026, 1 May to 30 September):

| Cell | pooled | partial pooling | own shared inputs |
|---|---|---|---|
| Chashma lead 1 | +0.20 / +0.15 | +0.22 / +0.16 | +0.15 / +0.14 |
| Jinnah lead 1 | +0.30 / +0.15 (interval crosses 0 in 2026) | +0.31 / +0.20 (crosses 0 in 2026) | 0.00 / 0.00 |
| Jinnah lead 14 | +0.22 / +0.23 (crosses 0) | +0.23 / +0.24 (crosses 0) | -0.09 / -0.08 |
| Tarbela inflow lead 7 | -0.25 / -0.27 | -0.16 / -0.14 | -0.15 / -0.14 |

## What we found

1. **No result for pooling.** The one passing cell also passes for the control, so it comes from the new inputs, not from sharing data.
2. **Scale-free inputs help Chashma at lead 1** (+0.14 to +0.22 in both years, intervals above 0), with or without pooling. Expressing upstream flow relative to the node's own flow seems to suit the main stem. This is exploratory: one cell, below the 2-cell bar.
3. **Pooling helps Jinnah a lot in one year and is noisy in the other** (+0.30 and +0.15 at lead 1; +0.22 and +0.23 at lead 14), but the 2026 intervals cross 0 at leads 1 to 7. Pooling hurts the headwaters (Tarbela inflow, Warsak) and Mangla outflow, whose behaviour differs from the main stem.
4. Pooling is a family that could work with more series of the same kind; here the 7 series are too different (natural inflows, dam releases, barrages).
