<!-- Converted from sds.docx. The original .docx is in ../docx/. -->

**DARYA**

A digital twin of the Indus river system for flood monitoring and forecasting

**Software Design Specification (SDS)**

Version 1.0  |  December 2026  |  Final Year Project

**Project team**

M. Ali Mubashir: data collection pipeline, baseline models, Python backend

Rohail Najmi: satellite water detection, GNN model, Next.js dashboard

Hasaan Hameed: database and cleaning, testing and evaluation, alerts and risk view

Darya is a research prototype and decision-support tool. It is not an official flood-warning service; official warnings come from PMD-FFD and the Federal Flood Commission.

# Document control

| Version | Date | Change | Author |
|---|---|---|---|
| 0.1 | 15 Oct 2026 | Context documents, architecture and flow drafted | Team |
| 0.5 | 06 Dec 2026 | Forecast module and experiment framework added (E0 to E11) | Team |
| 1.0 | 16 Dec 2026 | Full SDS for the mid defense: FFC daily flows, 19-node network, test design | Team |

# Table of contents

# 1. Introduction

## 1.1 Purpose

This Software Design Specification describes how Darya is built: its architecture, its data, its components and their interfaces, and how the design is tested. It is written for the project team, our advisor and the evaluation panel, and it is the reference for the remaining milestones (M3 to M5).

## 1.2 Scope

Darya collects satellite, rainfall and river data for the Indus river system in Pakistan, keeps a versioned state for every river reach, forecasts river flow 1 to 3 days ahead, and shows explained flood risk levels on a web map. The prototype covers 21 nodes (dams, barrages and gauges) on the Indus, Kabul, Jhelum, Chenab, Ravi and Sutlej, joined by 20 directed reaches.

- **In scope:**  ingestion of six data sources, a PostgreSQL/PostGIS twin state, Sentinel-1 water mapping per reach, baseline and machine-learning forecasts with honest uncertainty, mapping to FFC flood categories, a FastAPI service and a Next.js dashboard.

- **Out of scope:**  issuing official warnings, controlling dams or barrages, urban flash floods, and forecasts beyond 7 days.

## 1.3 Definitions and acronyms

| Term | Meaning |
|---|---|
| Node | A point of interest: dam, barrage, headworks or gauge, with a stable slug id such as tarbela |
| Reach | The stretch of river between two consecutive nodes; the basic unit of the twin |
| Twin state | The latest known value of everything about a reach, versioned so history is never lost |
| cfs (cusecs) | Cubic feet per second, the native unit of Pakistani flow data; kept in field names (inflow_cfs) |
| Lead time | How many days ahead a forecast looks (lead 1 = tomorrow) |
| pNSE | Persistence Nash-Sutcliffe efficiency: 0 = as good as 'tomorrow equals today', 1 = perfect |
| WAPDA / FFC / PMD-FFD | Water and Power Development Authority / Federal Flood Commission / Pakistan Meteorological Department Flood Forecasting Division |
| GloFAS, IMERG | Global Flood Awareness System (modelled flow); NASA satellite rainfall |
| ADR | Architecture Decision Record: one recorded design decision, kept in docs/DECISIONS.md |

## 1.4 References

- IEEE 1016-2009, Standard for Information Technology: Systems Design, Software Design Descriptions.

- Project documents: docs/ARCHITECTURE.md, docs/FLOW.md, docs/DATA.md, docs/DECISIONS.md, docs/PROGRESS.md.

- Federal Flood Commission annual flood reports (2014 to 2023) and flood classification thresholds.

- Werner and van Dijk (2005): published travel times on the Indus main stem.

# 2. System overview

In this project a digital twin means three things: Darya keeps a computer model of the river network; the model is regularly updated from real observations and keeps every past state; and the model is used to forecast the next 1 to 3 days. The dashboard is only one way of looking at the twin.

## 2.1 Problem context

Pakistan's 2022 floods affected about 33 million people. Flow data exists, but it is spread across agencies, formats (spreadsheets, scanned PDFs, gridded files) and delays. Darya joins these sources into one consistent, timestamped view, adds short-range forecasts with honest uncertainty, and explains why a reach is at risk.

## 2.2 Design goals and constraints

| Goal or constraint | How the design meets it |
|---|---|
| No future leakage | Every row keeps observed_on and ingested_at; forecasts read only data available at issue time t (as-of window, tested) |
| Native units | Flow in cusecs, level in feet, storage in MAF; the unit is part of every field name |
| Provenance | Raw files are stored unchanged; every observation records source, observed_on, ingested_at, flags |
| Extensibility | A new river or source means a new collector and graph nodes, not a redesign |
| Honesty | Models must beat persistence; results count only against bars written before the run |
| Low cost | Free data sources only; one Linux host; GPU time from the university or Colab |

# 3. Architectural design

Darya uses a layered, modular monolith: one backend and one database shared by separate modules for ingestion, the twin, forecasting, risk and the API. Each module has one job and a clear boundary. The frontend talks only to the API; it never reads the database or external sources.

![](media/sds/image01.png)

Figure 1. Layered system architecture of Darya

## 3.1 Module decomposition

| Module | Responsibility | Key code |
|---|---|---|
| ingest/<source> | Fetch, parse, validate, normalise and load one source; idempotent re-runs | app/ingest/wapda, ffc, glofas, imerg, pmd, sentinel1 |
| twin | Nodes, reaches and the river graph; versioned reach state (append-only) | app/models, app/twin (planned) |
| forecast | As-of data windows, baselines and ML models, intervals, evaluation | app/forecast |
| risk | Map forecast flow to FFC categories, write reasons, apply alert rules | app/risk (planned) |
| api | REST routers and Pydantic schemas; OpenAPI is the frontend contract | app/routes |
| frontend | Map, river schematic, reach panel, day slider, results and sources pages | apps/frontend/src |

## 3.2 Processing pipeline

![](media/sds/image02.png)

Figure 2. End-to-end order of operations (docs/FLOW.md)

Collectors run on each source's cadence (daily for WAPDA, FFC and GloFAS; every few hours for IMERG; per satellite pass for Sentinel-1). After new data lands, the twin writes a new state version. A daily forecast run at issue time t (08:00 PKT) reads the twin as of t, writes forecasts with uncertainty back, and the risk module converts them into categories, reasons and alerts.

![](media/sds/image03.png)

Figure 3. Sequence of one daily forecast cycle

## 3.3 Key design decisions

| ADR | Decision | Reason |
|---|---|---|
| 001, 002 | FastAPI backend; Next.js frontend | Python for data science; typed React UI with server rendering |
| 003, 026 | PostgreSQL with PostGIS | One reliable store for tables and reach geometry |
| 019 | One table per source | Sources differ in shape and cadence; loaders replace only their own rows |
| 021, 022 | GloFAS v4.0; IMERG averaged per catchment | Free, global, daily; catchments traced on GloFAS's map |
| 027 | Google Earth Engine for Sentinel-1 | Calibrated images without downloading terabytes |
| 050 to 052 | FFC peaks and daily flows in their own tables | 13 extra measured nodes; FFC's own dates kept |
| 010 to 016 | MapLibre, Tailwind, TanStack Query, Recharts | Open-source map and charts; cached API calls |

# 4. Data design

## 4.1 Data sources

| Source | Provides | Coverage | Loaded |
|---|---|---|---|
| WAPDA Hydel Synopsis | Dam level, inflow, outflow | 6 sites, daily, Jul 2022 to Oct 2026 | 7,668 rows |
| FFC annual reports | Daily inflow/outflow, level | 19 nodes, Jul to Oct 2014-18, 2020-23 | 20,237 rows |
| FFC peak tables | Yearly peak flow and date | 19 nodes, 2010 to 2025 | 302 rows |
| PMD rainfall | Daily gauge rain (mm) | 120 stations, 1981 to 2015 | 651,552 rows |
| GloFAS v4.0 | Modelled discharge (m3/s) | 21 nodes, 2015 to Nov 2026 | 91,182 rows |
| GPM IMERG Late | Catchment rainfall (mm) | 21 nodes, 2015 to Nov 2026 | 91,266 rows |
| Sentinel-1 SAR | Water and flood area (km2) | 20 reaches, Jun to Oct 2022-26 | 4,245 rows |

## 4.2 Database schema

![](media/sds/image04.png)

Figure 4. Simplified entity-relationship diagram

## 4.3 Data rules

- **Time:**  timestamps are stored as timezone-aware UTC and shown in PKT (UTC+5). Daily WAPDA values and PMD totals belong to a reporting day, so they are stored as a date.

- **Quality flags, not deletion:**  suspicious values (out of range, odd digit grouping, unreadable dates) are kept and flagged; cleaning happens in derived tables only.

- **Trust only per-day sheets:**  WAPDA 'Summary' and 'Monthly' sheets are ignored because they disagree with the daily sheets.

- **Frozen datasets:**  experiments read a frozen, hashed copy of the as-of long table so results can be reproduced.

## 4.4 Data dictionary (core tables)

| Table.column | Type | Unit | Meaning |
|---|---|---|---|
| nodes.node_id | text (PK) | - | Stable slug, e.g. tarbela, chashma |
| nodes.river, structure | text | - | River name; dam, barrage, headworks or gauge |
| ffc_daily_flows.observed_on | date | PKT day | FFC reporting day (kept on FFC's own date) |
| ffc_daily_flows.inflow_cfs | numeric | cusecs | Daily inflow at the structure |
| ffc_daily_flows.outflow_cfs | numeric | cusecs | Daily outflow (release) downstream |
| ffc_daily_flows.level_ft | numeric | feet | Reservoir level (Tarbela, Mangla, Chashma) |
| daily_observations.field | text | - | e.g. level_ft, inflow_cfs, outflow_cfs, storage_maf |
| *.ingested_at | timestamptz | UTC | When Darya stored the row (provenance) |
| *.flags | text[] | - | Quality flags such as from_last_year_column, odd_digit_grouping |
| sentinel1_reach_water.flood_km2 | numeric | km2 | Water outside the JRC normal-water mask |

# 5. Component design

## 5.1 Ingestion

Every source follows the same five steps: fetch (store the raw file unchanged), parse (format to records), validate (date, unit, range and cross-checks such as total outflow = turbine + other), normalise (node id and unit-named field) and load (replace only this source's rows, so re-runs are safe).

| Source | Parser | Notable rule |
|---|---|---|
| WAPDA | sheet_finder, sheet_parser | Skip stale template sheets; back-fill gaps from 'last year' columns (flagged) |
| FFC daily | daily_flow_parser (pdfplumber) | Keep FFC's own dates; Tarbela outflow equals WAPDA's previous day |
| FFC peaks | peaks_reader (hand transcription) | PDF text is scrambled, so tables were typed and double-checked |
| PMD | sheet_parser, station_names | Impossible days (31 Feb) never stored; trace codes kept as text |
| GloFAS | grid_reader | Read each node's matched grid cell; one model version for training and live |
| Sentinel-1 | water_threshold | Otsu threshold near the river edge, -16 dB fallback, JRC normal-water mask |

### Satellite water detection

- **Discover:**  list Sentinel-1 images over the study area each month in Earth Engine and group them into passes.

- **Preprocess:**  mosaic each pass, median-filter against speckle, read at 40 m only inside each 10 km reach strip.

- **Detect water:**  Otsu's threshold on pixels near the normal river edge; fall back to -16 dB if Otsu fails.

- **Separate floodwater:**  subtract the JRC permanent-water layer (seasonality of 10 months or more).

- **Store:**  water, normal water and flood area (km2), coverage and threshold per reach and pass. A U-Net trained on Sen1Floods11 or Kuro Siwo is the planned upgrade.

## 5.2 Forecast module

![](media/sds/image05.png)

Figure 5. Forecast module components

The forecast module turns the twin into model inputs without leakage, trains models, adds calibrated intervals and scores them. Baselines are persistence (tomorrow = today), climatology and ridge regression on upstream flows. Advanced models include kernel ridge (the one confirmed gain, R5C), a CMAL mixture network for uncertainty, a regulation-aware routing model and LSTM transfer learning. Adaptive conformal inference (AgACI) keeps 80% intervals honest as conditions change.

## 5.3 Risk and alerts

Forecast flow is compared with each site's published FFC thresholds: Low, Medium, High, Very High and Exceptional (for example Tarbela: 250,000 / 375,000 / 500,000 / 650,000 / 800,000 cfs). Sites without thresholds use the normal range for that time of year. Each assessment carries its main reasons (rising flow upstream, heavy recent rain, level above the seasonal normal) and the forecast range. A simple rule raises an alert when a forecast crosses a category or rises quickly.

## 5.4 API interface

All responses carry units in field names and UTC timestamps. The frontend's hand-written types will be replaced by a client generated from /openapi.json (ADR-012).

| Method and path | Returns | Used for |
|---|---|---|
| GET /timeline | First and last day that can be shown | Day slider |
| GET /network | Nodes with flood limits; reaches with river paths | Map and schematic |
| GET /state?day= | Inflow, outflow, level per node (measured or modelled) | Panel values |
| GET /risk?day= | Category, forecast peak, range, reasons per reach | Reach colours, reach panel |
| GET /alerts?status=active&day= | Active alerts | Alert list |
| GET /water?day= | Latest satellite water per reach | Flood water on the map |
| GET /nodes/{id}/series?day= | 14 days of flow and rain, 3-day forecast | Panel charts |

## 5.5 Dashboard

The Next.js dashboard shows a MapLibre map with reaches coloured by risk, a river line schematic, and a panel per station with current values, a threshold staff, the forecast with its uncertainty band and data freshness. A day slider moves from the past, through today, to three days ahead. The results page shows real experiment scores and the sources page lists every dataset. Values that are modelled rather than measured are styled differently, and reaches without data are marked 'Not assessed'.

# 6. River network design

The river is a directed graph from upstream to downstream. It is drawn by hand from agency documents, including link canals that HydroRIVERS does not contain, and checked against HydroRIVERS. Published travel times on the main stem let a downstream forecast use upstream flows from several days earlier.

![](media/sds/image06.png)

Figure 6. The 21-node Indus river graph with published travel times

| Reach (main stem) | Published travel time | Design use |
|---|---|---|
| Ghazi Barotha to Jinnah (Kalabagh) | 3 days | Upstream flow 3 days earlier explains Jinnah |
| Jinnah to Chashma | 0.5 day | Same-day or next-day routing |
| Chashma to Taunsa | 2.5 days (about 3.75 measured in 2010) | Lead 1-2 forecasts at Taunsa |
| Taunsa to Guddu | 4 days | Panjnad joins here, adding the eastern rivers |
| Guddu to Sukkur | 1 day | Short reach between barrages |
| Sukkur to Kotri | 3 days | Last structure before the delta |

Travel times above are prior values (Werner and van Dijk, 2005). The Darya experiments re-estimate them from the FFC daily flows by finding the lag at which upstream and downstream flows agree best.

# 7. Users and use cases

![](media/sds/image07.png)

Figure 7. Use case diagram

| Actor | Goal | Main flow |
|---|---|---|
| Flood analyst / viewer | See where risk is rising | Open map, pick a reach, read category, reasons and forecast |
| Researcher (team) | Add data and compare models | Run a collector, freeze a dataset, run an experiment, read the report |
| Scheduler (system) | Keep the twin current | Run collectors on cadence, then the daily forecast and risk update |

# 8. Requirements

## 8.1 Functional requirements

| ID | Requirement | Status |
|---|---|---|
| FR-01 | Ingest WAPDA daily dam sheets into a validated table | Done |
| FR-02 | Ingest FFC daily flows and annual peaks for 19 nodes | Done |
| FR-03 | Ingest PMD rainfall, GloFAS discharge and IMERG rainfall | Done |
| FR-04 | Compute water and flood area per reach from Sentinel-1 | Done |
| FR-05 | Flag suspicious values without deleting them | Done |
| FR-06 | Build model inputs as of issue time t with no future data | Done |
| FR-07 | Forecast flow 1 to 3 days ahead at every measured node | Done (experiments) |
| FR-08 | Give each forecast an 80% interval with checked coverage | Done (experiments) |
| FR-09 | Map forecasts to FFC flood categories with reasons | In progress |
| FR-10 | Raise and close alerts by simple rules | Planned (M4) |
| FR-11 | Serve state, risk, alerts and series through a REST API | Planned (M4) |
| FR-12 | Show the map, schematic, reach panel and day slider | Done (sample data) |
| FR-13 | Keep every past twin state (append-only history) | Planned (M4) |
| FR-14 | Report every experiment against persistence on a leaderboard | Done |

## 8.2 Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Correctness: no forecast or backtest may use data published after its issue time |
| NFR-02 | Transparency: every displayed value shows its unit, timestamp and whether it is measured or modelled |
| NFR-03 | Reproducibility: experiments read a frozen, hashed dataset and a config written before the run |
| NFR-04 | Performance: dashboard pages respond within 2 s on the planned single host |
| NFR-05 | Maintainability: one module per concern; tests mirror the app layout (ADR-008) |
| NFR-06 | Safety of wording: no output is phrased as an official flood warning |

# 9. Deployment design

![](media/sds/image08.png)

Figure 8. Planned deployment (Docker Compose on one Linux host)

Three containers (frontend, backend with jobs, database) start with one command. The raw archive and satellite files live on an attached volume. Development uses a hosted PostgreSQL (ADR-007) and a local Python 3.14 virtual environment.

# 10. Test design

## 10.1 Strategy

- **Unit tests (pytest, Vitest):**  every parser, cleaning rule, metric and leakage check has small fixture-based tests.

- **Integration tests:**  marked 'integration'; they run against the database and are kept out of the fast suite.

- **Experiment tests:**  each experiment has a config written before the run, a pass bar, a block bootstrap and a placebo where possible, so a lucky result cannot count.

- **Acceptance tests:**  the dashboard is checked against the test cases below before the final demo.

## 10.2 Test cases

| ID | Test case | Expected result | FR | Result |
|---|---|---|---|---|
| TC-01 | WAPDA date stored as Excel serial, text or datetime | All three read as the same date | 01 | Pass |
| TC-02 | Dash or blank WAPDA cell | Stored as missing, not as zero | 01, 05 | Pass |
| TC-03 | FFC peak with odd digit grouping | Kept as written and flagged | 02, 05 | Pass |
| TC-04 | PMD day 31 February | Not stored | 03, 05 | Pass |
| TC-05 | GloFAS negative value | Flagged, value unchanged | 03, 05 | Pass |
| TC-06 | Sentinel-1 bimodal backscatter | Otsu splits water from land; -16 dB fallback | 04 | Pass |
| TC-07 | Window at issue time t | Contains no value from t or later | 06 | Pass |
| TC-08 | IMERG Late for the previous day | Hidden until it is published | 06 | Pass |
| TC-09 | Adaptive conformal update | Never uses an unknown observation | 08 | Pass |
| TC-10 | Persistence forecast scored | pNSE exactly 0 | 14 | Pass |
| TC-11 | Flow above the High threshold | Category High shown in the UI | 09, 12 | Pass |
| TC-12 | Time shown in the dashboard | UTC stored, PKT displayed | 12 | Pass |
| TC-13 | API returns state for a day | Values with units and timestamps | 11 | Planned |
| TC-14 | New WAPDA load re-run | Only WAPDA rows replaced | 01 | Pass (integration) |

## 10.3 Automated test results (16 December 2026)

| Suite | Files | Tests passed | Notes |
|---|---|---|---|
| Backend fast suite (pytest -m 'not integration') | 85 | 388 | 2 FFC parser files need pdfplumber in the venv |
| Backend integration tests | - | 57 (deselected) | Run against the dev database |
| Frontend (Vitest) | 3 | 9 | Time formatting, network, risk categories |

## 10.4 Evaluation design and results to date

Every model is compared with persistence ('tomorrow equals today'), which is hard to beat at 1 to 3 days on a large regulated river. Each experiment writes its question, data, folds and pass bar into a config file before it runs, and a block bootstrap gives a 95% interval for every difference. Results so far:

| Experiment | Finding | Number |
|---|---|---|
| E1 baselines | Ridge on upstream flows is the model to beat on the main stem | +0.4 pNSE over persistence |
| E2, E3, E8, E10 | Neural nets, graph models, routing and foundation models do not beat ridge | 0.1 to 0.32 pNSE |
| E6 / N6 intervals | 80% intervals are too narrow on flood days | 55 to 62% coverage |
| N2 delays | A WAPDA sheet one day late costs more than any model gains | All 24 main-stem costs significant |
| R5C kernel ridge | Nonlinear model confirmed at Chashma lead 1 on four years | +0.14 to +0.36 pNSE |
| R5F on FFC (19 nodes) | Chashma gain holds on 6 unseen seasons; Tarbela gain does not | +0.07 (8 of 9 seasons) |
| B2 ungauged node | With 18 training nodes a learned GloFAS correction beats raw GloFAS | NSE 0.45 vs -0.10 |

# 11. Project plan and risks

![](media/sds/image09.png)

Figure 9. Milestones M1 to M5 (October 2026 to June 2027)

| Risk | Impact | Mitigation |
|---|---|---|
| Short measured history (WAPDA from Jul 2022) | Models overfit; few flood days | FFC flood seasons 2014-2023; data request to FFD |
| Dam releases are human decisions | Below-dam flow is hard to forecast | Use measured releases; honest intervals |
| Publication delays | Stale inputs at issue time | Model the delay; measured in experiment N2 |
| Scanned or scrambled PDFs | Wrong values in wrong rows | Hand transcription with double checks and flags |
| Satellite revisit gaps | Missed peaks | Use Sentinel-1 for mapping, not forecasting |

# Appendix A. FFC flood categories used by Darya

Thresholds are published by the Federal Flood Commission (flood classification page, retrieved 6 Dec 2026). Values are flow in cusecs at or above which the category starts.

| Site | Low | Medium | High | Very High | Exceptional |
|---|---|---|---|---|---|
| Tarbela | 250,000 | 375,000 | 500,000 | 650,000 | 800,000 |
| Chashma | 250,000 | 375,000 | 500,000 | 650,000 | 800,000 |
| Taunsa | 250,000 | 375,000 | 500,000 | 650,000 | 800,000 |
| Guddu | 200,000 | 350,000 | 500,000 | 700,000 | 900,000 |
| Sukkur | 200,000 | 350,000 | 500,000 | 700,000 | 900,000 |
| Kotri | 200,000 | 300,000 | 450,000 | 650,000 | 800,000 |
| Mangla | 75,000 | 110,000 | 150,000 | 225,000 | 300,000 |
| Marala | 100,000 | 150,000 | 200,000 | 400,000 | 600,000 |
| Trimmu | 150,000 | 200,000 | 300,000 | 450,000 | 600,000 |
| Panjnad | 150,000 | 200,000 | 300,000 | 450,000 | 600,000 |
| Nowshera | 60,000 | 90,000 | 140,000 | 200,000 | 400,000 |

# Appendix B. Repository layout

| Path | Contents |
|---|---|
| apps/backend/app/ingest | One package per source: parsers, cleaning, loaders |
| apps/backend/app/forecast | As-of windows, models, intervals, metrics, evaluation |
| apps/backend/app/models | SQLAlchemy tables (13 models) |
| apps/backend/scripts | Command-line jobs: ingest_*, build_*, run_experiment_* |
| apps/backend/experiments | Configs (TOML), reports, leaderboard |
| apps/backend/tests | pytest suite mirroring the app layout |
| apps/frontend/src | Next.js app: map, schematic, reach panel, results, sources |
| docs | Architecture, flow, data, decisions (ADRs) and progress |
