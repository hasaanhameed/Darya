# Round 3 plan: snow, glacier melt and forecast rain (S1 to S2)

Written 12 Dec 2026, **before any Round 3 data was downloaded or any Round 3 model was run**. Work happens on the `experiments` branch only. Nothing is merged into `main`.

Research prototype. Nothing here is an official flood warning.

## Why

Rounds 1 and 2 found that a ridge on the upstream flows is the model to beat, and that nothing built from the same data adds a clear, novel gain. Every model so far sees only flows, satellite water extent and observed rain. It does not see **temperature, snow or glacier melt**, which drive the Indus in spring and early summer, and it does not see **rain forecasts**, which are the main thing an operational forecaster has that we do not use. Round 3 tests both.

## Data (no account, key or payment)

Open-Meteo (https://open-meteo.com, free for non-commercial use, no key, CC BY 4.0 data, attribution required). Recorded as ADR-047.
- **Archive API, ERA5-Land** hourly `temperature_2m`, `snowfall`, `snow_depth`, `precipitation` at 16 fixed points over the upper Indus, Kabul and Jhelum catchments (list in `app/ingest/openmeteo/catchment_points.py`). Treated as available **5 days late** (ERA5 latency), the conservative reading.
- **Previous-runs API, ECMWF IFS 0.25°** `precipitation_previous_day1..3` at the same points. Exists from January 2024 only. Forecast of day D issued L days before D, from a run that is out by 03:00 UTC on the issue day.
- Raw responses go to `data/openmeteo/raw/` (git-ignored, never edited). Derived daily tables go to `data/derived/openmeteo/`.

**Not used, and what it would need:** MODIS snow cover needs a NASA Earthdata login, or the Google Earth Engine project already in `.env`. Neither is used here. If you want it, say so.

## Amendments made before any Round 3 model was run

Both are about data quality and were found while checking the downloaded files. No forecast, score or bar had been looked at.
1. Open-Meteo's `era5_land` model has no hourly snowfall or precipitation. The archive product is therefore `era5_seamless` (ERA5-Land temperature and snow depth, ERA5 snowfall and rain). Where the plan says ERA5-Land, read this.
2. ERA5-Land reports glacier ice as snow depth (33 m on average at the Baltoro point). Each point's snow depth is capped at 3 m before averaging.

## Rules that apply to every experiment

- Same frozen dataset (`observations_4950843294d9`), 30-day purge, ridge penalty chosen on earlier supplementary years only (`forward_choose_parameter`).
- **Forward in time only.** Test years 2025 and 2026, each fitted on earlier years only. No cross-validated number counts.
- Metric: persistence-NSE (`base_cfs` = last known flow, day T-1). The baseline for each comparison is the same model without the new inputs, fitted the same way.
- Uncertainty: 95% block-bootstrap interval (10-day blocks, 1000 resamples) of the paired difference.
- **A result counts only if it clears its bar in both 2025 and 2026.** One year is a "no".
- Headline cells are fixed below, now. Anything else is exploratory and labelled as such. Cells are not added, dropped or re-windowed after seeing results.
- Commit pattern as in Round 2. Never commit data, `.env`, model weights or `experiments/runs/`.

## Three bars

- **Bar U (useful for the product):** the primary bar of the experiment is met.
- **Bar N (novel enough to report):** Bar U **and** every control of the experiment is passed **and** the mechanism check agrees (the gain sits where the physics says it should). "Novel" here means a clear, controlled, forward-in-time result that Rounds 1 and 2 did not already show. It is not a claim about the literature; the write-up would still need a literature check.
- Otherwise: **no result**, reported as such.

## S1: temperature, snow and degree-day melt features

**Question.** Do temperature, snowfall, snow depth and degree-day melt features for the upper Indus, Kabul and Jhelum catchments improve forecasts, most at longer leads and early in the melt season?

**Inputs added to the baseline ridge** (all read at day T-5 or earlier): per catchment (upper Indus, Kabul, Jhelum), daily mean temperature, positive degree-days over the last 7 and 30 days, cumulative positive degree-days since 1 March, snow depth and its 7-day change, 7-day snowfall. A target gets the catchments upstream of it: Tarbela inflow/outflow = upper Indus; Warsak = Kabul; Mangla = Jhelum; Jinnah = upper Indus + Kabul; Chashma = all three. The baseline is the default ridge (own, dam, upstream, season) fitted by the same code.

**Leads.** 1, 2, 3 (as before) and **7 and 14** (new; target day T+h-1, same persistence base). Longer leads are where melt should matter.

**Hypotheses.**
- H1: at lead 7 and 14, the snow ridge beats the baseline ridge on May to September target days.
- H2: the gain is larger at 14 than at 3 days, and larger on 15 April to 30 June target days (early melt) than on July to September.

**Headline cells (6).** series `tarbela_inflow`, `jinnah_outflow`, `chashma_outflow` × leads 7 and 14; target days 1 May to 30 September.

**Primary bar (Bar U).** In at least **2 of the 6 headline cells**, the paired difference in persistence-NSE (snow ridge minus baseline ridge) has a 95% interval entirely above 0 **and** is at least +0.05, in **both** 2025 and 2026.

**Controls (all needed for Bar N).**
- C1 placebo: replace each snow feature by the same day of year from a different year (the earlier of the available years, fixed rule: shift by 1 year, wrapping). If the placebo also meets the primary bar in 2 or more cells, no credit.
- C2 day-of-year only: a baseline that adds the same number of day-of-year harmonics (sin/cos of 2, 3 and 4 cycles a year) must not meet the primary bar against the baseline in 2 or more cells either. (Otherwise "melt features" are just a calendar.)
- C3 temperature only (degree-day features, no snow): reported so we know whether snow adds anything beyond temperature. Not a pass/fail control.

**Mechanism check (for Bar N).** The gain on 15 April to 30 June target days must be at least as large as on July to September in a majority of the cells that meet the primary bar, and the gain at lead 14 must be at least that at lead 3 (same series, pooled over years).

**Honest limit stated in advance.** Measured flows start in July 2022. Forecasting 2025 can learn from about 2.5 years, and only two earlier melt seasons (2023, 2024). A null result here is weak evidence against melt features; a positive one needs the controls.

## S2: archived ECMWF rain forecasts with perfect-prognosis training

**Question.** Round 1 (E4) found that only *future* observed rain helps clearly, and called that an upper bound. Does a real archived rain **forecast** (ECMWF IFS, issued before the target day) give any of that gain?

**Method (perfect prognosis).** The archived forecasts exist only from January 2024, so a forward model for 2025 has no forecast history to learn from. The model is therefore trained with **ERA5-Land rain of the target day** as the input and, at test time, given the **IFS forecast** for that day (`precipitation_previous_day<lead>`, summed over the UTC day and averaged over the target's upstream points). This is the standard "perfect-prog" approach. Its weakness is that the training input is cleaner than the test input; that is part of what is being tested.

**Inputs added to the baseline ridge:** for lead h, rain of target day T+h-1 over the target's upstream catchment points (mean and the sum of the day and the day before, both from the forecast of the same run family), for leads 1, 2 and 3.

**Hypothesis H3.** The ridge with IFS-forecast rain beats the baseline ridge on July to September target days.

**Headline cells (6).** series `jinnah_outflow`, `chashma_outflow`, `tarbela_inflow` × leads 2 and 3; target days 1 July to 30 September.

**Primary bar (Bar U).** In at least **2 of the 6 headline cells**, persistence-NSE difference (forecast-rain ridge minus baseline ridge) has a 95% interval entirely above 0 and is at least +0.03, in **both** 2025 and 2026.

**Controls (all needed for Bar N).**
- C4 oracle: the same ridge given ERA5-Land rain of the target day at test time as well. Reported as the ceiling; the forecast version must not beat it by more than noise (a sanity check that no future information leaks in).
- C5 shuffled forecast: the forecast rain series shifted by 30 days. Must not meet the primary bar.
- C6 climatological rain (the day-of-year mean of ERA5-Land rain) in place of the forecast. Must not meet the primary bar.

**Mechanism check (for Bar N).** The gain at lead 2 or 3 must not be smaller than at lead 1 in a majority of the passing cells (forecast rain matters for what has not yet fallen upstream, so it should help the longer leads at least as much).

## If a round finds nothing

Round 4 is designed from what Round 3 shows (for example, if snow helps only the early melt, a melt-season-only model; if forecast rain helps a single node, a node-specific model) and written down with its bars before it runs. Maximum three rounds (Rounds 3 to 5). The run also stops if a data source needs an account, key, payment or terms.

## Order

| # | Experiment | Needs |
|---|---|---|
| 1 | S1 temperature, snow and degree-day features | Open-Meteo archive (no key) |
| 2 | S2 archived ECMWF rain forecasts | Open-Meteo previous-runs API (no key) |
