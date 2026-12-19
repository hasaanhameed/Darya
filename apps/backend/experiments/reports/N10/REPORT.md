# N10: a fair foundation-model row (ridge on the series' own past only)

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question:** E10 showed zero-shot Chronos is about as good as persistence and far behind the ridge at the main stem. But Chronos saw only the series' own history and the ridge also saw the upstream gauges, so the comparison was not fair. If the ridge sees only the same own history, is Chronos still behind?

**Setup:** Dataset `observations_4950843294d9.csv` (sha256 `4950843294d9d6d6...`). Same folds as E1 (hold out one year, 30-day purge; test years 2022 and 2025 primary, supplementary years choose the ridge penalty). Models, scored on identical rows (2,851 rows in 2022, 7,605 in 2025 across series and leads; Chronos needs at least 14 known context days):
- `persistence`
- `chronos_zero_shot`: Chronos-Bolt small, 128-day context, no fine-tuning, no covariates (the E10 headline, chosen before any score was seen; stored E10 forecasts, not re-run)
- `ridge_own_lags`: ridge on the series' own last 3 days only
- `ridge_own_lags_season`: the same plus day of the year
- `ridge_all_inputs`: the E1 ridge with dam, upstream and season inputs (the E10 comparison row)

Monsoon days, persistence-NSE, mean over the series of each group; 95% block-bootstrap intervals for the paired differences per series, lead and year. Config `experiments/configs/N10.toml`, run `python -m scripts.run_experiment_n10` (107 s).

## Result (persistence-NSE, monsoon, lead 2; other leads in `pnse_by_group_primary_years.csv`)

| Group | Year | Chronos | Ridge, own lags | Ridge, own lags + season | Ridge, all inputs |
|---|---|---|---|---|---|
| main stem | 2022 | -0.11 | 0.01 | 0.02 | 0.45 |
| main stem | 2025 | -0.01 | 0.03 | 0.13 | 0.44 |
| boundary inflow | 2022 | 0.09 | 0.06 | 0.16 | 0.17 |
| boundary inflow | 2025 | 0.17 | 0.14 | 0.18 | 0.18 |
| headwater | 2022 | -0.03 | -0.01 | 0.03 | -0.04 |
| headwater | 2025 | -0.09 | -0.20 | -0.02 | -0.67 |

Series and lead combinations (out of 6 main stem, 6 boundary inflow, 9 headwater) where the paired difference has an interval above zero in **both** 2022 and 2025 (`paired_differences.csv`):

| Comparison | Main stem | Boundary inflow | Headwater |
|---|---|---|---|
| ridge own lags vs Chronos | 0 | 0 | 0 |
| ridge own lags + season vs Chronos | 1 | 0 | 0 |
| ridge own lags vs persistence | 0 | 2 | 0 |
| ridge own lags + season vs persistence | 0 | 2 | 0 |
| ridge all inputs vs ridge own lags | 6 | 0 | 1 |

## What we found

- **On equal information the foundation model is no worse than a ridge.** Chronos and the own-lags ridge are statistically indistinguishable in every group (0 of 21 series-lead combinations clearly better in both years). Adding the day of the year helps the ridge a little (main stem 0.02 to 0.18, mostly at lead 3), but only one main-stem combination (Jinnah at lead 3, by a margin whose interval just clears zero) is clearly ahead of Chronos in both years. Nobody beats persistence at the main stem using own history alone (0 of 6).
- **The E10 gap was upstream information, not model quality.** Giving the ridge the upstream gauges lifts the main stem from about 0.0 to 0.30 to 0.45, and this is clearly better than the own-lags ridge in both years for all 6 main-stem combinations. Chronos was never the weak part; the information it was given was.
- **Boundary inflows are the only place own history helps.** Both own-lags ridge variants and Chronos beat persistence there by 0.05 to 0.18 (2 of 6 combinations clearly in both years for the ridges), which is mostly the seasonal pattern; the all-inputs ridge adds little (0 of 6 clearly better than own-lags).
- **Headwater releases stay unpredictable from history.** All rows are near or below persistence, and Mangla in 2025 drags the group down for the larger models, as in E1 and N4.

## What this means

A foundation model does not need to be adopted for Darya's own-history baseline: a three-lag ridge with the season does as well and costs nothing, and neither beats persistence on the main stem. The case for a *covariate-capable* foundation model (decision 4 in `docs/PLAN_ROUND2.md`) depends on whether it can use the upstream gauges as well as the ridge does, and no evidence for that exists yet. This closes the open comparison from E10: the earlier result "Chronos is far behind the ridge" is true but is explained by missing upstream inputs.

## Limits

- Chronos was run zero-shot from the stored E10 forecasts, with no fine-tuning and no covariates (route b of E10 was not possible).
- Only one Chronos setting (the headline, small with a 128-day context) was compared. E10 found other settings differ by up to about 0.15 at single series.
- Two test monsoons, 7 series, and a short record. The paired intervals are wide; "no clear difference" does not mean "equal".
- The own-lags ridge penalty was chosen on the supplementary years only, as in E1.
