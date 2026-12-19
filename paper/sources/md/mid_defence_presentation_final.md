<!-- Text of mid_defence_presentation_final.pptx, one section per slide. The original .pptx is in ../docx/. -->

## Slide 1

Mid defence  ·  Final Year Design Project

Darya

A digital twin of the Indus River system

M. Ali Mubashir  ·  Rohail Najmi  ·  Hasaan Hameed
Advisor: Dr. Ayesha Maqbool
SEECS, NUST, Islamabad  ·  December 2026

Research prototype. Not an official flood warning.

Tarbela

Warsak

Mangla

Jinnah

Chashma

Taunsa

Panjnad

Guddu

Sukkur

Kotri

Marala

The 21 sites and 20 river stretches Darya models

Speaker notes: Introduce the team and the project in one sentence: Darya is a live computer copy of the Indus river system for flood monitoring and 1 to 3 day forecasts. The map on the right is drawn from our own node coordinates: squares are dams, diamonds are barrages and headworks, the circle is the Nowshera gauge; the thick line is the Indus main stem from Tarbela to Kotri.

## Slide 2

NDMA supervises Darya; WAPDA and PMD supply its data

With Dr. Junaid Aziz Khan

NDMA operations room

NDMA

Dr. Junaid Aziz Khan, Deputy Manager, Technical Wing

Agreed to be Darya's industrial supervisor, representing NDMA.

[Key takeaway from the visit]

Data partners

WAPDA

Daily dam and barrage operations

Sites

6 dams and barrages, Tarbela to Chashma

Period

Jul 2022 to Oct 2026

Rows in Darya

7,668

Used for

measured flow: every forecast target

PMD

Daily station rainfall

Stations

120, linked to river catchments

Period

1981 to 2015

Rows in Darya

651,552

Used for

rain virtual gauges

2

Speaker notes: We visited NDMA and met Dr. Junaid Aziz Khan, Deputy Manager of the Technical Wing, who has agreed to be Darya's industrial supervisor on behalf of NDMA. Say what you saw in the operations room and what NDMA needs from a tool like Darya. WAPDA and PMD are our data partners: we did not visit them, they provided data. WAPDA's daily operations sheets for 6 dams and barrages since July 2022 are the only measured flow we have, so every forecast target comes from them. PMD's daily rainfall at 120 stations from 1981 to 2015 is what the rain virtual gauges are built and tested on.

## Slide 3

What Darya is: the system architecture

A versioned copy of the river network, updated from real data, that forecasts flow 1 to 3 days ahead and turns it into flood levels and alerts.

External sources

WAPDA
dam and barrage flows

FFC
flood reports

PMD
station rainfall

NASA IMERG
satellite rainfall

GloFAS
global flood model

Sentinel-1
satellite radar

HydroRIVERS
river shapes

Backend

Scheduler
daily runs (planned)

Ingestion
7 collectors: fetch, parse, flag bad values, load each file once

Twin
river graph, 'as of' any time

Forecast
fill-first, ridge, 80% ranges

Risk and alerts
flood levels, on/off alerts

Scenario engine
what-if routing (planned)

API
Serves the dashboard. Same answers for live view and replay

Database: PostgreSQL + PostGIS
Every value keeps its source and the time it arrived; results are only added, never overwritten.

write rows

read as of t, write results

Dashboard

Web dashboard
Map and river schematic
Site panels: forecast, range, measured skill
Day slider: replay any day
Gauge-off simulation
Results and sources pages

Duty officer or analyst, in a browser

Built or working prototype

Planned

3

Speaker notes: This is the recap and the architecture in one picture (SDS section 3.1). Walk it left to right: seven external sources come in through one collector each; every value lands in PostgreSQL with PostGIS, keeping its source and the time it arrived. The twin answers 'what did we know at time t', which is what makes fair replay and testing possible. Forecast reads the twin as of the forecast time, fills missing gauges first, and writes forecasts with 80% ranges; risk turns them into flood levels and alerts. The API is the only door: the dashboard never reads the database. Dashed parts, the scheduler and the scenario engine, are planned for releases R2 to R5.

## Slide 4

Seven data sources, about 866,000 rows

Each source has its own collector: read the original file, flag bad values (never silently fix them), load into PostgreSQL + PostGIS, and keep the source, date and load time on every value.

| Source | Type | What it gives Darya | Coverage | Rows |
|---|---|---|---|---|
| WAPDA daily operations | Measured | Dam and barrage inflow, outflow and level, 6 sites | Jul 2022 to Oct 2026 | 7,668 |
| FFC daily flows | Measured | Flood-season flows, 19 sites | 2014 to 2023 (no 2019) | 20,237 |
| FFC annual peaks | Measured | Yearly peak flows, 19 sites, copied by hand | 2010 to 2025 | 302 |
| PMD station rainfall | Measured | Daily rain at 120 stations, linked to catchments | 1981 to 2015 | 651,552 |
| NASA IMERG | Satellite | Rainfall over each site's catchment | 2015 to 2026 | 91,266 |
| GloFAS | Model | Modelled river flow at all 21 sites | 2015 to 2026 | 91,182 |
| Sentinel-1 radar | Satellite | Flood-water area per river stretch | Jun to Oct, 2022 to 2026 | 4,245 |
| Total |  |  |  | about 866,000 |

Raw files are never edited, and re-running a collector adds no duplicates. FFC peaks had a scrambled PDF text layer, so we copied them by hand: they agree with WAPDA within a few percent at Chashma and Jinnah, and with FFC daily flows at a median ratio of 0.99.

4

Speaker notes: Seven sources, about 866,000 rows. The key column is Coverage: measured river flow from WAPDA only starts in July 2022, and FFC daily flows only cover flood seasons. That shortage shapes every experiment result on the next two slides. Raw files are never edited, bad values are flagged rather than fixed, and we keep each owner's units (cusecs, feet).

## Slide 5

Forecasting: a simple ridge model beats every complex one

58 experiments, each with a pass mark written down before it ran:

12 passed

16 partly

30 failed

Skill 2 days ahead at Jinnah and Chashma, Jul to Sep 2025

0 = no better than repeating today's flow, 1 = perfect

Against the targets in our SRS (replays of past monsoons)

| SRS | Requirement | Target | Result |  |
|---|---|---|---|---|
| SCI-05 | Alerts catch Low-level floods | 80%, 20% false alarms | 85%, 2.4 days early, 15% false | Met |
| SCI-03 | Error vs a simple forecast (CRPS) | at most 95% | about 90% | Met |
| SCI-04 | 80% range holds the real flow | 70 to 90% of days | 74 to 79% of days | Met |
| SCI-02 | New model's gain at Chashma | +0.03 in both years | +0.14 to +0.36, 4 years | Met |
| Demo | Forecast skill, days 1, 2, 3 | above 0 | 0.14, 0.19, 0.22 | Met |
| SCI-04 | 80% range on flood-level days | shown to users | 55 to 62% of days | Short |

The new model is kernel ridge, confirmed on years never used to choose it (2022, 2024 to 2026). Did not beat ridge: neural and graph networks, Chronos, GloFAS, snow and rain-forecast inputs, transfer learning. Not solved: dam releases, which operators decide; at Mangla, Darya assumes the last release continues.

5

Speaker notes: Explain the baseline first: the simplest forecast is that tomorrow looks like today, and every score is measured against it. The chart is the same as the dashboard's results page: ridge regression on upstream flows beat every more complex model, because measured flow only exists at 6 of 21 sites since 2022. The table links the experiments to the SRS: four scientific-quality requirements are met in replay. Be upfront about the last row: on flood days the ranges are too narrow, and the dashboard says so. These cross-validated scores flatter real time; forward in time, ridge scores 0.23 in 2025 and 0.25 in 2026.

## Slide 6

Virtual sensors: estimating readings where no gauge reports

Rebuilding a WAPDA gauge while it is dark

NSE on years the model never saw: 1 = perfect, above 0.75 is very good

| Test | Result | Compared with |
|---|---|---|
| River flow |  |  |
| A river point left out of the network | NSE 0.98 | its graph neighbours |
| Chashma forecast while Tarbela is dark | skill +0.5, +1.6 | plain model, which collapses |
| Sentinel-1 water area + GloFAS, below Jinnah and Chashma | NSE 0.64 to 0.74 | GloFAS alone: +0.18, +0.24 |
| Upper gauges standing in for Guddu and Sukkur (V1) | failed | its pass rule |
| Rainfall (120 PMD stations, tested on 2010 to 2015) |  |  |
| Chance of heavy rain, 20 mm or more | AUC 0.95 | nearest gauge: skill below 0 |
| Two-scale kriging, chosen per month | 0.07 mm lower error | ordinary kriging; ties best neural model |
| Range that holds wet-day rain (Mondrian conformal) | 64% of days | one shared range: 32% |
| Best of 20+ models vs what gauges allow | r 0.68 vs 0.96 | gauge density is the limit |

A station that never had a gauge is still best served by GloFAS (NSE 0.50). Satellite water area only works on wide braided reaches, not gorges or dam ponds.

6

Speaker notes: This is the part we think is most publishable. A virtual sensor estimates a reading where or when no gauge reports. Flow: a neural network rebuilds a dark WAPDA gauge at NSE 0.94, against 0.68 for ridge and 0.50 for GloFAS. Filling the gap first is what keeps Chashma's forecast alive when Tarbela stops reporting. V1 failed honestly: the upper gauges cannot stand in for Guddu and Sukkur. Rain: co-located gauges agree at r 0.96, but the best of more than 20 models reaches 0.68, so the limit is how dense the gauge network is, not the model.

## Slide 7

Progress: where we are on 17 December

Task

Start

End

Oct

Nov

Dec

Jan

Feb

Mar

Apr

May

Jun

Done

Research and planning

28 Sep

15 Nov

In progress

Data ingestion pipelines

12 Oct

20 Dec

Requirements and design (SRS, SDS)

12 Oct

20 Dec

Dashboard and demo

12 Oct

20 Dec

Experiments

30 Nov

20 Dec

Planned

Move models into the system

1 Jan

31 Jan

API and replay

1 Feb

28 Feb

What-if scenarios

1 Feb

31 Mar

Testing, evaluation and deployment

1 Mar

30 Jun

Today, 17 Dec

Done

Still to do

Done work is backed by dated commits and the progress log.

7

Speaker notes: The orange line is today. Everything above the 'Planned' group is done or finishing this week, backed by dated commits, the progress log and the decision records. The last two weeks were the busiest: FFC records, PMD station links, the SRS and SDS, and the dashboard demo on real 2022 data. Next: the chosen models move into tested Darya code in January, the full API and replay mode in February, what-if scenarios in February and March, then the scheduler, logins, evaluation and deployment through June.

## Slide 8

Requirements: 52 of 91 functional requirements built

Functional requirements (91)

| Category | Built | Not built yet |
|---|---|---|
| Data collection | 15 | 2 |
| River network and twin | 4 | 3 |
| Dashboard | 11 | 1 |
| Forecasting and risk | 11 | 5 |
| Alerts | 4 | 6 |
| Replay and results | 5 | 1 |
| What-if scenarios | 1 | 13 |
| Administration | 1 | 8 |
| Total | 52 | 39 |

Non-functional requirements (45)

| Category | Built | Not built yet |
|---|---|---|
| Performance | 2 | 6 |
| Reliability | 1 | 5 |
| Security | 2 | 6 |
| Maintainability | 7 | 1 |
| Usability and privacy | 4 | 3 |
| Scientific quality | 6 | 2 |
| Total | 22 | 23 |

Built = implemented, or working in a prototype.

8

Speaker notes: Simple version: of 91 functional requirements, 52 are built (17 fully implemented, 35 working in a prototype) and 39 are not built yet. Data collection, the dashboard and forecasting are mostly built; what-if scenarios and administration are the big remaining blocks. Of 45 non-functional requirements, 22 are built (7 implemented, 15 prototype); most remaining ones are performance, reliability and security, which come with deployment. If asked about testing: 294 backend unit tests and 14 dashboard tests pass on main today; of the 20 SRS test cases, 2 passed, 5 are met in experiments, 1 is partly checked and 12 wait for later releases.

## Slide 9

Live demo

Simulation based on training data

Speaker notes: Open the dashboard on the 2022 replay. Move the day slider into August 2022, open a site panel to show the forecast, its range and its measured skill, follow the risk colours downstream, switch off Taunsa, Guddu or Sukkur from the box on the map to show the gauge-off simulation, then open an alert and its reasons. The screenshot is a fallback if the live demo fails.

## Slide 10

References

Data and documents

Darya team (2026). Software Requirements Specification (SRS) and Software Design Specification (SDS), v1. SEECS, NUST.
WAPDA (2022 to 2026). Daily hydel synopsis: dam and barrage operations. Water and Power Development Authority, Lahore.
Federal Flood Commission (2023, 2025). Annual Flood Reports. Ministry of Water Resources, Islamabad.
Pakistan Meteorological Department (1981 to 2015). Daily station rainfall records. PMD, Islamabad.
Harrigan, S. et al. (2020). GloFAS-ERA5 operational global river discharge reanalysis 1979 to present. Earth System Science Data, 12, 2043 to 2060.
Huffman, G. J. et al. (2020). Integrated Multi-satellitE Retrievals for GPM (IMERG). NASA Goddard Space Flight Center.
Gorelick, N. et al. (2017). Google Earth Engine: planetary-scale geospatial analysis for everyone. Remote Sensing of Environment, 202, 18 to 27.
Lehner, B. and Grill, G. (2013). Global river hydrography and network routing. Hydrological Processes, 27(15), 2171 to 2186.
Otsu, N. (1979). A threshold selection method from gray-level histograms. IEEE Trans. Systems, Man, and Cybernetics, 9(1), 62 to 66.

Methods

Nash, J. E. and Sutcliffe, J. V. (1970). River flow forecasting through conceptual models, part I. Journal of Hydrology, 10(3), 282 to 290.
Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. Technometrics, 12(1), 55 to 67.
Kratzert, F. et al. (2018). Rainfall-runoff modelling using Long Short-Term Memory networks. Hydrology and Earth System Sciences, 22, 6005 to 6022.
Ke, G. et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. Advances in Neural Information Processing Systems, 30.
Ansari, A. F. et al. (2024). Chronos: learning the language of time series. Transactions on Machine Learning Research.
Muñoz-Sabater, J. et al. (2021). ERA5-Land: a state-of-the-art global reanalysis dataset for land applications. Earth System Science Data, 13, 4349 to 4383.
Vovk, V., Gammerman, A. and Shafer, G. (2005). Algorithmic Learning in a Random World. Springer.
Zaffran, M. et al. (2022). Adaptive conformal predictions for time series. Proceedings of ICML 2022, PMLR 162.
Cressie, N. (1993). Statistics for Spatial Data, revised edition. Wiley.

10

Speaker notes: Data sources and our own SRS and SDS first, then the methods behind each experiment family: NSE and ridge for forecasting; LSTM/GRU, LightGBM and Chronos as comparison models; ERA5-Land for the snow inputs; conformal prediction (Mondrian and adaptive) for the ranges; kriging for the rain virtual gauges.
