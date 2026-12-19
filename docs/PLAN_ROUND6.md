# Round 6 plan: exhausting the remaining families

Written 12 Dec 2026, **before any Round 6 model was run**. `experiments` branch only. Research prototype; nothing here is an official flood warning.

## Why another round

Rounds 3 to 5 failed for one reason: measured flows start in July 2022, and the developer has confirmed that no older measured flow exists for Pakistan. So the question for this round is not "which input is missing" but **"which modelling family can do more with the data we have"**. The goal is to leave no family untested before the results are written up.

What was already tested (Rounds 1 to 5): ridge, LightGBM, trend, climatology, Muskingum (E1); GRU/LSTM and ridge + network (E2); graph models (E3); IMERG rain (E4); Sentinel-1 (EO-1); state updating of a GloFAS/rain twin (E7); a regulation-aware routing network (E8); peak weighting (E9); zero-shot Chronos (E10, N10); GloFAS (E11); a hurdle release model (N4); conformal intervals (E6, N5); snow features (S1); rain forecasts (S2); a GloFAS prior (S3); a seasonal column (S4).

Families **not yet tested**, and tested here:

| ID | Family | Idea in one line |
|---|---|---|
| R1 | Online learning | Refit the ridge every week on everything known so far, including the earlier part of the test year; optionally weight recent data more. |
| R2 | Forecast combination | Average the ridge and persistence (equal weights, no fitting). |
| R3 | Error correction | Correct the ridge with its own latest known error, the correction learned online. |
| R4 | Transfer across series | One ridge pooled over all 7 series on shared inputs, and per-series ridges pulled toward it. |
| R5 | Nonlinear, data-efficient | Kernel ridge (RBF) and nearest-analogue forecasts. |
| R6 | Reservoir-operation physics | Near full pool a dam must pass its inflow: switch the release forecast to the inflow forecast. |
| R7 | Physics-based hydrology | A calibrated snow-and-glacier conceptual model (HBV type) driven by ERA5, run forward with historical weather (ensemble streamflow prediction), alone and as one column in the ridge. |
| R8 | Transfer across basins | A rainfall-runoff LSTM trained on other snow-fed basins (GRDC-Caravan, CC BY 4.0), applied to the Indus headwaters. Pre-registered in an amendment before it runs, once the data has been inspected. |

Not run, with reason: recursive versus direct forecasting (E2 showed the direct head ties ridge; recursion needs every upstream input forecast as well, and errors compound); a bias-corrected GloFAS input (E11 and S3: GloFAS has no learnable day-to-day signal at these nodes); fine-tuning a time-series foundation model (E10: with about 1,000 days per series it learns persistence).

## Common rules

Same frozen dataset `observations_4950843294d9`, forward in time, test years 2025 and 2026, fitted on earlier data only (30-day purge, except where the experiment itself is online learning, which uses only data known at the issue time), penalties chosen on earlier supplementary years. A result counts only if it clears its bar in **both** 2025 and 2026. Persistence-NSE, 95% block bootstrap (10-day blocks, 1,000 resamples) of the paired difference against the plain forward ridge on identical rows.

**Grid G** (used by R1 to R5): series `tarbela_inflow`, `jinnah_outflow`, `chashma_outflow` × leads 1, 3, 7, 14 = 12 cells; target days 1 May to 30 September. A cell passes if the difference is at least **+0.03** (leads 1 and 3) or **+0.05** (leads 7 and 14) with the interval above 0 in both years.

**Bar U** for each experiment: at least **2 cells pass** on its grid. **Bar N** (novel) adds: the experiment's own control does not pass 2 cells, and no grid cell has an interval entirely below 0 in both years (no hidden damage).

Because about ten variants are tested, a single 2-cell pass will be checked against the all-year window and the other series before it is called a result.

## R1: online learning

Variants: `refit_weekly` (the ridge is refit every 7 days on all rows whose target day is before the issue day; penalty fixed at the value chosen for the yearly fit); `refit_weekly_decay` (the same, with each training row weighted by `0.5 ** (age_days / 365)`). Control: `refit_weekly_shuffled` (the refit uses the test year's earlier rows with their targets shuffled within the year, so extra rows add no real information). H: the earlier part of the current year carries information about this year's regime (operator behaviour, snowpack), so refitting helps most at lead 1 to 3 at the dams' downstream nodes and late in the season.

## R2: forecast combination

Variant: `mean_ridge_persistence`, the mean of the ridge and persistence forecasts in log space. Control: none needed beyond baseline (no parameter is fitted). H: the ridge's errors at long leads are partly variance; averaging with persistence lowers it.

## R3: error correction

At issue day T the ridge's lead-h forecast for day T−1 (issued at T−h) has a known error. Variant `error_corrected`: add `phi_h × that error` (in log space), with `phi_h` estimated by least squares on all earlier pairs known at the issue time (expanding window, starting from the training years' in-sample errors). Control: `error_corrected_lag30` uses the error from 30 days earlier. H: errors persist for a few days, so this helps at lead 1 to 3.

## R4: transfer across series

All seven series share inputs: own log-flow lags 1 to 3, log of the sum of measured upstream outflows at lags 1 to 3 (0 plus a flag for headwaters), dam level lags (0 plus a flag where none), day-of-year sine and cosine. Variants: `pooled` (one ridge on all series' rows, plus series intercepts); `partial_pooling` (each series' ridge on the shared inputs pulled toward the pooled weights, penalty chosen on supplementary years). Control: `own_shared_inputs` (per-series ridge on the same shared inputs, no pooling). H: pooling multiplies the training rows by about 7.

## R5: nonlinear, data-efficient

Variants: `kernel_ridge` (RBF kernel on the standardised default inputs; penalty and width chosen on supplementary years from a 4 × 4 grid); `analogues` (mean change of the 10 nearest training days in standardised input space). Control: baseline ridge. H: some flow responses (spill, barrage operation) are nonlinear and a smooth kernel can use them without overfitting.

## R6: reservoir-operation physics

At Tarbela (maximum conservation level 1,550 ft) and Mangla (1,242 ft), once the reservoir is near full the operator must release about the inflow. Variant `full_pool_switch`: if the last known level is within `m` ft of full, the outflow forecast is the ridge's inflow forecast for that day; otherwise the ridge's outflow forecast. `m` from {1, 2, 5} ft, chosen on supplementary years. Control `random_switch`: the same number of days switched, at random days of the same months. **Grid D**: `tarbela_outflow`, `mangla_outflow` × leads 1, 2, 3, 7; target days 1 July to 30 September (8 cells); same pass rule as Grid G; Bar U is 2 cells.

## R7: physics-based hydrology (HBV type)

**Model.** One conceptual model per headwater catchment (upper Indus → Tarbela inflow; Jhelum → Mangla inflow; Kabul → Warsak outflow). Inputs: daily ERA5 precipitation and temperature from Open-Meteo at the catchment's points (ADR-047), extended back to 2000 for spin-up and climatology. Five elevation bands from the points' elevations with a fixed lapse rate (−6.5 °C/km); per band a degree-day snowpack, a glacier-melt term above a fixed glacier elevation, a soil-moisture store, and two linear reservoirs. About 9 parameters, calibrated per test year on gauge flows before the test year (30-day purge) with differential evolution, objective KGE on the flow.

**Forecast.** At issue day T the model runs on known weather up to T−5 (ERA5 latency). From T−4 on it runs once for each earlier year's weather of the same calendar days (ensemble streamflow prediction); the forecast is the ensemble median.

Variants: `hbv_esp` (alone, scaled so its simulated flow on day T−1 equals the last observation); `ridge_plus_hbv` (the default ridge plus one column, the HBV-predicted log change from T−1 to the target day). Control: `ridge_plus_hbv_placebo` (that column taken from a model run on the neighbouring year's weather). **Grid H**: `tarbela_inflow`, `mangla_inflow`, `warsak_outflow` × leads 3, 7, 14; target days 1 May to 30 September (9 cells); pass rule as Grid G; Bar U is 2 cells for `ridge_plus_hbv`. Bar N adds: the placebo does not pass 2 cells, and `hbv_esp` alone has positive persistence-NSE at lead 14 at Tarbela in both years (the physics works on its own, not only as a correction).

## R8: transfer across basins

Pre-registered later in an amendment, before any R8 model is fitted, once the GRDC-Caravan basin list has been inspected (which basins are snow- or glacier-fed, which forcing variables match what Open-Meteo provides).

## After Round 6

Whatever Round 6 shows, the final step is the write-up (option A), with every round's result and bar.

## Amendment 1 (12 Dec 2026, after R5, before R5C was run): confirm kernel ridge on unused years

R5 missed its bar (1 cell), but kernel ridge was positive at every Jinnah and Chashma cell and, outside the grid, at Tarbela outflow. Those cells were found by looking at 2025 and 2026, so they are confirmed on years that Rounds 3 to 6 did not use as test years.

**R5C.** Same kernel ridge (same grid and choice rule) against the same plain ridge, on identical rows.
- **Check 1, forward in time, test year 2024** (fitted on data before 2024 only, about 1.5 years, 30-day purge; penalty chosen on the earlier supplementary year 2023).
- **Check 2, the original cross-validation (ADR-033), test year 2022** (fitted on the other years, 30-day purge). This shares training data with 2025 and 2026 but tests unseen 2022 days.

**Cells (6), named now:** Chashma lead 1, Jinnah leads 1 and 14, Tarbela outflow leads 3, 7, 14; target days 1 May to 30 September (2022: from 1 July, when the record starts).

**Confirmed** if at least **3 of the 6 cells** have a difference of at least +0.03 (lead 1, 3) or +0.05 (leads 7, 14) with the 95% interval above 0 in **both** checks, and no cell of the six is clearly worse (interval below 0) in either check. Mangla is excluded from any use of kernel ridge because R5 showed it is unsafe there; this is stated as a limit, not hidden.

## Amendment 2 (12 Dec 2026, after R7, before any R8 model was fitted): R8 becomes transfer from a simulator

**Why the planned R8 cannot run.** GRDC-Caravan (Zenodo 15349031, CC BY 4.0, no account) was inspected: it has **no station in Pakistan or the Indus basin** (no gauge in 24 to 37.5° N, 60 to 80° E). 851 of its basins are snow-fed (snow fraction at least 0.3, area at least 1,000 km²), mostly in Canada, the USA and Scandinavia. Zenodo served this machine at about **5 KB/s** (measured: 0.58 MB in 120 s), so the roughly 300 MB of time series for those basins would take about 17 hours. Cross-basin transfer from Caravan is recorded as **not run, for bandwidth**, not for lack of merit.

**R8 instead: transfer from a simulator to the gauges.** The idea is the same, pretraining where data is plentiful and adapting where it is scarce, but the plentiful data is GloFAS's simulated flow from 2015 (about 10 years per node) instead of other basins.

- **Network.** One small LSTM (hidden size 32, 60-day input window) with three outputs, the log change of flow at leads 3, 7 and 14. Inputs per day: the series' log flow minus its mean on the training data, catchment weather (ERA5 sea-level temperature and precipitation, as in R7) lagged so that only weather up to T-5 is seen, and day of year (sine, cosine).
- **Pretraining** on GloFAS flow at Tarbela, Mangla, Warsak, Jinnah and Chashma, 2015 to the test year minus a 30-day purge. **Fine-tuning** on the gauge flows of the three Grid H series before the test year (30-day purge), with a lower learning rate. Fixed epochs and rates, set now; mean of 5 seeds.
- **Variants:** `pretrained_finetuned`; `pretrained_only` (GloFAS-trained network applied to gauge flows, zero-shot). **Control:** `scratch` (the same network and epochs, trained on the gauges only).
- **Grid H and bars as for R7:** `tarbela_inflow`, `mangla_inflow`, `warsak_outflow` × leads 3, 7, 14, May to September, against the default ridge. Bar U: `pretrained_finetuned` passes 2 cells. Bar N adds: `scratch` does not pass 2 cells (so the gain comes from pretraining).
