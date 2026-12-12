# R2: forecast combination (ridge averaged with persistence)

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** averaging forecasts often beats each one when data are short. Does the mean of the ridge and persistence (log scale, no fitted weight) beat the ridge? Same data, folds, Grid G and Bar U as R1. Files: `paired_differences.csv`, `verdict.csv`.

## Result: no cell passes; the average is worse

0 of 12 cells pass; Chashma lead 1 is clearly worse in both years. Differences against the ridge are negative almost everywhere: Tarbela inflow -0.04 to -0.15, Chashma -0.05 to -0.08, Jinnah about 0 at leads 1 to 7 and -0.04 at lead 14.

## What we found

The ridge is not overfitted toward variance in a way that averaging fixes: halving its change from the last known flow just throws away half of its real signal. The ridge already shrinks toward persistence by its penalty, which is chosen forward in time, so a further fixed shrink only hurts.
