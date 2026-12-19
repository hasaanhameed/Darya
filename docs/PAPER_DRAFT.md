# What can two and a half years of gauges teach a flood forecast? Pre-registered experiments on the regulated upper Indus

*Draft, 12 Dec 2026. Darya is a research prototype and decision-support tool, not an official flood-warning service. Nothing here is a flood warning.*

Every number below comes from a committed report under `apps/backend/experiments/reports/<ID>/REPORT.md`; the ID is given in brackets. The overall tables are in `reports/SUMMARY.md`.

## Abstract

Flood forecasting on the Indus in Pakistan has to work with very little measured flow. The daily WAPDA sheets give river flows at only 6 of the 21 points of interest, and only from July 2022. We built a leakage-checked dataset (gauges, GloFAS, IMERG, Sentinel-1, ERA5) and tested 1-to-14-day flow forecasts in about 30 experiments. From Round 3 on, every hypothesis and its pass bar was written down and committed before the model was run. A result counts only if it beats the reference forward in time, in both 2025 and 2026, with a 95% block-bootstrap interval above zero.

A ridge regression on the last three days of measured flows is hard to beat. It gains about 0.2 to 0.4 persistence-NSE on the main stem. Neural, graph, routing and foundation models, rainfall forecasts, satellite water extent, snow and degree-day features, GloFAS priors, online learning, forecast combination, error correction, pooling across series, a reservoir full-pool rule, a calibrated snow-and-glacier model (HBV type) with ensemble streamflow prediction, and an LSTM pretrained on GloFAS all fail their bars.

The one exception is a **kernel ridge with an RBF kernel on the same inputs**. Its gains were found in 2025 and 2026, then confirmed on two years never used for testing (2022 and 2024), on cells named in advance. It improves Chashma at lead 1 by +0.14 to +0.36 and Tarbela outflow at leads 3 and 7 by +0.05 to +0.35, with intervals above zero in all four years. The gain comes from flood flows and from days near full reservoir pool. On a short record of a regulated river, adding information did not help, but a smooth nonlinear function of the same information did.

## 1. Introduction

The 2022 and 2025 floods showed that the Indus needs forecasts several days ahead. The data to build them is thin. Pakistan's public daily river data covers a handful of dams and barrages, and only since mid-2022. Much of the river is regulated, so flows reflect operators' decisions as well as the weather. Global products (GloFAS, satellite rainfall, reanalysis weather) cover the whole basin over long periods, but they are models or indirect measurements, not gauges.

This paper asks a practical question: **with the data that actually exists, which forecasting ideas add skill over a simple statistical baseline, and which only seem to?** We answer it with experiments designed against self-deception:
- leakage-checked inputs, with the time each value became available;
- evaluation forward in time;
- pre-registered hypotheses with explicit pass bars;
- placebo controls that keep the shape of a new input but destroy its information.

Our contributions are:
1. A broad, honest negative map: about 25 method families that do not beat a linear model on this record, with the reason for each.
2. One positive, confirmed result: kernel ridge, and where and why it works.
3. A reusable protocol for data-poor basins: frozen dataset, forward folds, both-years rule, placebos, and confirmation on unused years.

## 2. Study area and data

**Network.** 21 nodes of the Indus, Jhelum, Chenab and Kabul rivers, as a directed graph from upstream to downstream (`docs/ARCHITECTURE.md`).

**Gauges (WAPDA daily sheets).**
- Inflow, outflow and level at Tarbela, Mangla, Warsak, Ghazi Barotha, Jinnah and Chashma, from 1 July 2022 to 7 October 2026.
- Only the per-day sheets are parsed, with range checks (`docs/DATA.md`).
- Seven target series: Tarbela inflow and outflow, Mangla inflow and outflow, Warsak outflow, Jinnah outflow and Chashma outflow.
- Only five days in the record reach the FFC High category (E0).

**Other sources.**
- GloFAS v4 reanalysis discharge and IMERG Late catchment rainfall, both from 2015 at all 21 nodes.
- Sentinel-1 water extent along the reaches, from 2022.
- ERA5 weather (temperature, snowfall, snow depth, precipitation) at 16 fixed points from Open-Meteo, from 2000 (ADR-047).
- Archived ECMWF rain forecasts, from 2024.

**Frozen dataset.** One long table where every row carries its source, observation time and availability time. It is frozen as `observations_4950843294d9.csv` (SHA-256 recorded in `experiments/STATE.md`). Every experiment reads this file, so all results are comparable.

![Gauge data gaps](../apps/backend/experiments/reports/E0/gap_heatmap.png)
*Figure 1. Measured-flow coverage by node and day (E0). Most nodes have no gauge.*

## 3. Methods

**Task.** At issue day T, forecast the daily flow on day T+h−1 for leads h = 1 to 14 days. Only values available at T may be used. The newest gauge value is for T−1. ERA5 weather is available up to T−5.

**Reference model.**
- A ridge regression on the log change of flow from T−1.
- Inputs: the series' own last 3 days, its companion inflow or outflow, the reservoir level, upstream measured outflows, and the day of year.
- The penalty is chosen on earlier years only.
- This is the "default ridge" in every comparison.

**Metric.** Persistence-NSE, defined as 1 − SSE(model) / SSE(flow on T−1). It is 0 for "tomorrow equals today" and 1 for a perfect forecast.

**Folds.**
- Rounds 1 and 2 used leave-one-year-out cross-validation with a 30-day purge (ADR-033).
- N3 showed this flatters real-time skill. For example, main-stem ridge at lead 2 scores 0.36 cross-validated but 0.23 forward.
- From Round 3 on, every test is forward in time: fit on all data before the test year (30-day purge), and test on 2025 and on 2026.

**Uncertainty.** Paired differences against the reference, with a 95% block bootstrap (10-day blocks, 1,000 resamples) per year.

**Pre-registration.**
- Rounds 3 to 6 each have a plan (`docs/PLAN_ROUND3.md` to `docs/PLAN_ROUND6.md`), committed before any model ran. Each plan states the grid of cells, the minimum gain and the bar.
- A cell passes if the gain is at least +0.03 (leads 1 to 3) or +0.05 (leads 7 and 14), with the interval above 0, in both 2025 and 2026.
- Bar U (useful) needs at least 2 passing cells. Bar N (novel) also needs the placebo control to fail.
- Changes made after seeing data are written as dated amendments before the affected run.

## 4. Results

### 4.1 The baseline is strong where routing matters

On the main stem the ridge gains about 0.4 persistence-NSE at leads 1 to 3 under cross-validation (E1), and 0.07 to 0.23 forward in time (N3). At the dams the gain is 0.03 to 0.2. Releases at Mangla were held almost flat in 2025, so there persistence is nearly perfect and any model that moves loses (E1, N4).

![Ridge skill by lead](../apps/backend/experiments/reports/E1/skill_vs_lead.png)
*Figure 2. Persistence-NSE of the baselines by lead (E1).*

### 4.2 What does not help (and why)

Table 1 lists every family tested. "Cells" is the number passing the pre-registered bar (Rounds 3 to 6); Rounds 1 and 2 are summarised by their main finding.

| Family | Experiment | Result | Main reason |
|---|---|---|---|
| Pure neural sequence models (LSTM, TCN) | E2 | about 0.1 on the main stem | too little data |
| Ridge + neural residual | E2 | ties ridge | nothing left to learn |
| Graph neural networks | E3 | reversed and random graphs do as well | topology already in the upstream lags |
| Regulation-aware routing | E8 | 0.26 to 0.32 vs 0.45 | the release decision is the hard part |
| LightGBM, trend, Muskingum | E1 | below ridge | trees cannot extrapolate (E9) |
| Chronos foundation model (zero-shot) | E10, N10 | about persistence; equals an own-lags ridge | no upstream information |
| GloFAS as a forecast | E11 | no skill at 1 to 3 days | misses timing and peaks |
| IMERG rain, Sentinel-1 inputs | E4, EO-1 | +0.02 to +0.05 at best | flows already integrate them |
| Snow, snowfall, degree-day melt | S1 | 0 of 6 | gain matched by a placebo from another year |
| Archived ECMWF rain forecasts | S2 | 1 of 6, passes with shuffled rain too | no forecast-specific gain |
| Ridge pulled to a GloFAS prior | S3 | 0 of 6 | GloFAS dynamics do not predict GloFAS |
| GloFAS seasonal-change column | S4 | 0 of 6 | the curve adds nothing |
| Online learning, recency weights | R1 | 0 of 12 | no drift to track |
| Combination with persistence | R2 | 0 of 12, worse | the ridge's change is signal |
| Error correction | R3 | 0 of 12 | errors not persistent beyond the lags |
| Pooling across 7 series | R4 | 1 of 12, also for the control | series behave too differently |
| Nearest analogues | R5 | 1 of 12 | noisy |
| Full-pool reservoir rule | R6 | 0 of 8 | the rule holds; a hard switch adds error |
| HBV snow and glacier model + ESP | R7 | 0 of 9 | simulates well, cannot forecast changes |
| LSTM pretrained on GloFAS, fine-tuned | R8 | 0 of 9 | simulator dynamics differ from gauges |

Three of these deserve a closer look, because they *almost* work.

- **Physics simulates but does not forecast (R7).**
  - A 9-parameter HBV-type model, driven only by ERA5 at six points, reproduces Tarbela inflow with KGE 0.84 and 0.85 in years it never saw.
  - Used as a forecast, it has to replace the coming two weeks of weather with past years' weather. The last measured flow already carries the catchment state, so the ridge wins.
  - The physics explains the season but not the next week's changes.
- **Pretraining stabilises networks but does not beat the ridge (R8).**
  - Fine-tuning a GloFAS-pretrained LSTM gives much better results at Mangla than training from scratch: lead 14 scores 0.10 / 0.20 against −0.13 / −0.15.
  - In 2026, with twice the gauge data, it comes close to the ridge at Tarbela.
  - Networks may become competitive as gauge years accumulate.
- **Placebos matter.**
  - Snow features (S1) and rain forecasts (S2) each produced passing-looking gains. The same gains appeared when the input was replaced by another year's weather or shuffled.
  - Without placebos, both would have been reported as successes.

### 4.3 What helps: kernel ridge on the same inputs

**Exploratory finding.** Kernel ridge with an RBF kernel, using the same inputs as the default ridge, missed its R5 bar with 1 of 12 cells. But it was positive at every Jinnah and Chashma cell in both years, and outside the grid at Tarbela outflow.

**Confirmation.**
- Before running anything further, we named six cells and a bar (amendment 1 in `docs/PLAN_ROUND6.md`).
- We tested them on 2024 forward in time (fitted on about 1.4 years) and on 2022 under cross-validation (R5C).
- Three of the six cells passed in both checks, and none was clearly worse.

| Cell | 2022 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Chashma outflow, lead 1 | +0.19 | +0.14 | +0.35 | +0.36 |
| Tarbela outflow, lead 3 | +0.15 | +0.05 | +0.09 | +0.12 |
| Tarbela outflow, lead 7 | +0.22 | +0.13 | +0.24 | +0.35 |

*Table 2. Kernel ridge minus ridge, persistence-NSE, May to September. Every interval is above 0.*

![Kernel ridge gain by year](../apps/backend/experiments/reports/R5C/gain_by_year.png)
*Figure 3. Gain of kernel ridge over ridge at the three confirmed cells, with 95% block-bootstrap intervals.*

**Where the gain comes from.**
- At Chashma, days with flow above 300,000 cfs are 13 to 21% of the season but give 65 to 80% of the error reduction in every year.
- At Tarbela, days with the reservoir within 30 ft of full pool (1,550 ft) give most of the gain at lead 7: 66%, 32%, 88% and 71% in the four years.
- The data confirms why. Within 2 ft of full pool, the release equals the inflow (median ratio 1.00), against 0.88 at other times (R6).
- A linear model cannot represent such a switch. A hard-coded switch (R6) is too blunt. A smooth kernel learns it from the level and the inflow.

**Limits.**
- Jinnah is not confirmed: 2022 is negative.
- Headwater inflows do not gain.
- At Mangla, where 2025 releases were flat, kernel ridge loses badly (down to −5.6 at one cell). It should not be used there.

### 4.4 The system in real time

We replayed a candidate system on 2025 and 2026 with only the data available each day (N6). It combines ridge, fill-first for missing gauges, and CMAL intervals with adaptive conformal correction (AgACI).
- It is about 10% better than a calibrated persistence forecast on CRPS (0.906 and 0.896 of persistence) and on FFC-category probabilities, in both years.
- Its 80% intervals cover 79% and 74% of all days, but only 62% and 55% of days at or above FFC Low. Uncertainty on flood days is underestimated, and this must be shown to users.
- A WAPDA sheet published one day late costs more skill than any model gain found here (N2).

## 5. Discussion

**Why adding information fails here.**
- Most new inputs either repeat what the measured flows already contain (rain, satellite water, simulated flow), or carry the seasonal cycle, which a placebo reproduces.
- On 2.5 years, each new column costs more in variance than it brings in signal.
- R7 makes the mechanism visible: a good physical simulation still cannot tell the forecast what the next week's weather will do.

**Why a nonlinear function of the same inputs succeeds.**
- On a regulated river, the largest forecastable effects are operational: spill near full pool, and barrage behaviour at flood flows. They depend nonlinearly on level and flow.
- Trees cannot extrapolate to rare high flows (E9), and networks need more data (E2, R8).
- An RBF kernel ridge, with its penalty and width chosen forward in time, is smooth enough to extrapolate a little and flexible enough to bend.

**For other data-poor basins.** Our protocol caught two convincing-looking false positives (S1, S2) and confirmed one real effect (R5C).
- Its key pieces: forward folds, the both-years rule, placebos, and confirmation on years not used to find the effect.
- The cost is low, and the alternative is reporting noise.

## 6. Limitations

- **Short record.**
  - Only four monsoons and five High-category days; nothing at High is testable.
  - Test seasons of about 150 days show only large effects.
- **Many hypotheses.**
  - About 30 experiments were run. The confirmed result was checked on separate years, on cells named in advance, which guards against selection.
  - The 2022 check shares training data with the 2025 and 2026 fits.
- **Unverified assumptions.**
  - The WAPDA publication time (08:00 PKT the next day) and the ERA5 latency (T−5) are assumed, not verified.
  - R7's ridge penalty was chosen on years inside the HBV calibration period (stated in R7).
- **Data not used.**
  - GRDC-Caravan has no Indus station, and the snow-fed basins could not be downloaded at the measured 5 KB/s.
  - MODIS snow cover needs an Earthdata login that was not used.
  - No gauge data exists for the other 15 nodes.

## 7. Conclusion

On a regulated river with 2.5 years of gauges, a linear model on recent measured flows is the right default. Physics, simulations, weather and modern deep learning do not beat it reliably. The one robust improvement is a kernel model on the same inputs. It captures reservoir spill and flood-flow behaviour, and it is confirmed on four separate years. More gauge years, and gauges at the other nodes, matter more than any method tested here.

## Data and code

- **Code:** all on branch `experiments`.
- **Configs:** `apps/backend/experiments/configs/<ID>.toml`.
- **Runners:** `apps/backend/scripts/run_experiment_<id>.py`.
- **Reports:** `apps/backend/experiments/reports/<ID>/`.
- **Data:** the frozen dataset is rebuilt with `python -m scripts.build_forecast_dataset`.
- **Licences:** Open-Meteo data are CC BY 4.0 (non-commercial use of the API). GloFAS, IMERG and Sentinel-1 follow their providers' terms (`docs/DATA.md`).
