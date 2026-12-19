# S1: temperature, snow and degree-day melt features

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question (pre-registered in `docs/PLAN_ROUND3.md`):** do temperature, snowfall, snow depth and degree-day melt features for the upper Indus, Kabul and Jhelum catchments improve forward-in-time forecasts, most at long leads (7 and 14 days) and early in the melt season?

**Setup:** Frozen dataset `observations_4950843294d9`. ERA5 / ERA5-Land from Open-Meteo at 16 points, read 5 days late (ADR-047). Ridge, fitted forward in time for test years 2025 and 2026 (earlier years only, 30-day purge, penalty chosen on earlier supplementary years). Leads 1, 2, 3, 7 and 14. Five variants, all the same ridge with different inputs:
- `baseline`: the default ridge (own, dam, upstream, season).
- `snow`: baseline plus 7 features per upstream catchment (temperature, 7- and 30-day degree-days, degree-days since 1 March, snow depth and its 7-day change, 7-day snowfall).
- `temperature_only` (C3): the four temperature and degree-day features.
- `placebo` (C1): the same snow features taken from the same day of a neighbouring year.
- `calendar` (C2): baseline plus six day-of-year harmonics (2, 3 and 4 cycles a year) and no weather.

Bar U: in at least 2 of the 6 headline cells (Tarbela inflow, Jinnah outflow, Chashma outflow × leads 7 and 14; target days 1 May to 30 September), snow minus baseline has a 95% interval above 0 and at least +0.05 in **both** 2025 and 2026.

Files: `paired_differences.csv` (all variants, series, leads, windows), `verdict.csv`.

## Result: the bar is not met

| Variant vs baseline | Headline cells passing (of 6) |
|---|---|
| snow | **0** |
| temperature only | 0 |
| placebo | 0 |
| day-of-year harmonics | 0 |

Snow minus baseline, persistence-NSE, 1 May to 30 September (95% interval in brackets):

| Series | Lead | 2025 | 2026 |
|---|---|---|---|
| Tarbela inflow | 7 | -0.12 (-0.19 to -0.03) | -0.14 (-0.19 to -0.07) |
| Tarbela inflow | 14 | -0.10 (-0.23 to 0.01) | -0.10 (-0.18 to -0.03) |
| Jinnah outflow | 7 | +0.08 (-0.04 to 0.20) | +0.09 (-0.10 to 0.17) |
| Jinnah outflow | 14 | +0.03 (-0.02 to 0.08) | +0.05 (0.00 to 0.10) |
| Chashma outflow | 7 | -0.09 (-0.16 to -0.01) | -0.06 (-0.14 to 0.12) |
| Chashma outflow | 14 | -0.06 (-0.12 to 0.02) | -0.00 (-0.08 to 0.11) |

At Tarbela and Chashma the snow features make the forecast clearly **worse**, not better. At Jinnah the point estimates are positive but no interval clears zero in both years.

## What we found

1. **No result.** H1 is not supported. The extra inputs overfit: the model can learn from only about 2.5 years of measured flows and two earlier melt seasons, and 21 extra columns (for Chashma) are too many.
2. **Exploratory, not credited:** Jinnah lead 7 and 14 in the early-melt window (15 April to 30 June) shows differences of +0.05 to +0.15 with intervals above 0 in both years. But the **placebo** (weather from another year, same season) gives almost the same at lead 14 (+0.10 and +0.12), and temperature-only gives about half. So the gain is the seasonal cycle, not the melt signal. Bar N would have failed control C1 in any case.
3. **A calendar signal exists at long leads.** Baseline ridge already beats persistence at lead 14 for Tarbela inflow (0.42 and 0.58) and Chashma (0.29 and 0.39), and 6 day-of-year harmonics add a further +0.19 to +0.45 at Jinnah and Chashma lead 14 (point estimates; intervals cross 0 in one year, so this is also not a pass). With so few years the calendar shape is noisy; a better-estimated seasonal shape might help.
4. H2 (early melt larger, lead 14 larger than lead 3) was not tested for credit because Bar U failed.

## Limits

- Two test years and about 2.5 training years. A null here is weak evidence against melt physics, strong evidence against adding many weather columns to a ridge fitted on so few years.
- ERA5 at 16 points is coarse over glaciers; ERA5-Land snow depth was capped at 3 m per point because glacier ice is reported as snow (plan amendment, made before any model ran).
- ERA5 is read 5 days late, as in the archive. A live system would use forecast-model temperature, which is better and fresher.
- MODIS snow cover was not used (needs a NASA Earthdata login or the Google Earth Engine project).
