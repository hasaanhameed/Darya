# Round 5 plan: one seasonal-change column from seven GloFAS years (S4)

Written 12 Dec 2026, **before any Round 5 model was run**. `experiments` branch only. This is the last round allowed by the brief (Rounds 3 to 5). Research prototype; nothing here is an official flood warning.

## What Rounds 3 and 4 taught us

S1 (snow), S2 (rain forecasts) and S3 (GloFAS-prior ridge) all missed their bars. Extra columns hurt because the gauge record is about 2.5 years. S3 showed GloFAS's *day-to-day* dynamics do not transfer even to GloFAS itself. The only repeatable signal was the **seasonal cycle at 14 days** (six day-of-year harmonics, S1), but it was estimated badly (interval crossing 0 in one year).

So the idea is to give the ridge **one** low-noise seasonal column, estimated from many years, instead of six free harmonics learned from few. GloFAS has 7 years (2015 to 2021) before any gauge year. Even if its day-to-day dynamics are useless, the *typical change in log flow from day d to day d+h at this time of year* (snowmelt rise, monsoon rise, recession) is a smooth, large, seasonal quantity that a reanalysis may carry correctly.

## S4

**Feature.** For each target and lead h: `seasonal_change_h` = mean over GloFAS 2015 to 2021 of `log1p(flow at day D+h-1) - log1p(flow at day D-1)` for the same day of year, smoothed with a ±7-day window. One column per lead. Flows converted to cfs at the model input (ADR-034). Computed from 2015 to 2021 only, so it carries no test information.

**Variants (ridge, forward in time, test years 2025 and 2026, penalty chosen on earlier supplementary years):**
- `baseline`: default ridge.
- `clim_glofas`: baseline plus `seasonal_change_h` from GloFAS.
- `clim_gauge` (C9): baseline plus the same feature from gauge flows of years before the test year (30-day purge).
- `placebo` (C10): the GloFAS column shifted by 180 days.
- `calendar` (C2): baseline plus six day-of-year harmonics.

**Hypothesis H6.** `clim_glofas` beats `baseline` at leads 7 and 14, because it supplies the seasonal shape the gauge record is too short to learn.

**Headline cells (6).** `tarbela_inflow`, `jinnah_outflow`, `chashma_outflow` × leads 7 and 14; target days 1 May to 30 September.

**Bar U.** In at least 2 of 6 cells, `clim_glofas` minus `baseline` in persistence-NSE has a 95% block-bootstrap interval above 0 and is at least +0.05, in **both** 2025 and 2026.

**Bar N (novel), all required:**
1. Bar U.
2. `placebo` passes fewer than 2 cells.
3. `calendar` passes fewer than 2 cells (otherwise six harmonics are enough).
4. `clim_glofas` is at least as good as `clim_gauge` in 2025 in a majority of the passing cells (the long GloFAS record must add something the short gauge record cannot, when gauge data are scarcest).
5. No headline series with leads 1 to 3 (May to September) has an interval entirely below 0 in both years.

Rules as before: same frozen dataset, folds and protocol; cells fixed here; never commit data, `.env`, weights or `runs/`.

## After S4

This is the final round. The final report goes to the user whatever S4 shows, with the full list of results, what each bar said, and what is needed from the user (MODIS or other sources that need an account).
