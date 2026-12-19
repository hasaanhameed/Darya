<!-- Converted from srs.docx. The original .docx is in ../docx/. -->

**DARYA**

A digital twin of the Indus river system for flood monitoring and forecasting

**Software Requirements Specification (SRS)**

Version 1.0  |  December 2026  |  Final Year Project

**Project team**

M. Ali Mubashir: data collection pipeline, baseline models, Python backend

Rohail Najmi: satellite water detection, GNN model, Next.js dashboard

Hasaan Hameed: database and cleaning, testing and evaluation, alerts and risk view

Darya is a research prototype and decision-support tool. It is not an official flood-warning service; official warnings come from PMD-FFD and the Federal Flood Commission.

# Document control

| Version | Date | Change | Author |
|---|---|---|---|
| 0.1 | 15 Oct 2026 | Scope, users and first requirement list (from the approved proposal) | Team |
| 0.5 | 06 Dec 2026 | Forecast, interval and evaluation requirements added | Team |
| 1.0 | 16 Dec 2026 | Full SRS for the mid defense, aligned with SDS v1.0 | Team |

This SRS states what Darya must do. The companion Software Design Specification (Darya_SDS.docx, v1.0) states how it is built. Both use the same requirement and test-case IDs.

# Table of contents

# 1. Introduction

## 1.1 Purpose

This Software Requirements Specification defines the functional and non-functional requirements of Darya, its external interfaces, its data requirements and how each requirement will be verified. It is the agreement between the project team, our advisor and the evaluation panel about what the finished system must do by the final demo in June 2027.

## 1.2 Product scope

Darya collects satellite, rainfall and river data for the Indus river system in Pakistan, keeps a versioned state for every river reach, forecasts river flow 1 to 3 days ahead, and shows explained flood risk levels on a web map. The prototype covers 21 nodes (dams, barrages and gauges) on the Indus, Kabul, Jhelum, Chenab, Ravi and Sutlej, joined by 20 directed reaches.

| Goal | Measure of success |
|---|---|
| G1  One consistent view of scattered flood data | Six sources loaded into one database with units, dates and provenance |
| G2  Short-range flow forecasts | 1 to 3 day forecasts that beat persistence (pNSE > 0) at measured nodes |
| G3  Honest uncertainty | 80% intervals whose real coverage is checked, including on flood days |
| G4  Explained risk | Every reach shows an FFC flood category with the reasons behind it |

- **In scope:**  ingestion of six data sources, a PostgreSQL/PostGIS twin state, Sentinel-1 water mapping per reach, baseline and machine-learning forecasts with honest uncertainty, mapping to FFC flood categories, a FastAPI service and a Next.js dashboard.

- **Out of scope:**  issuing official warnings, controlling dams or barrages, urban flash floods, and forecasts beyond 7 days.

## 1.3 Definitions and acronyms

| Term | Meaning |
|---|---|
| Node | A point of interest: dam, barrage, headworks or gauge, with a stable slug id such as tarbela |
| Reach | The stretch of river between two consecutive nodes; the basic unit of the twin |
| Twin state | The latest known value of everything about a reach, versioned so history is never lost |
| cfs (cusecs) | Cubic feet per second, the native unit of Pakistani flow data; kept in field names (inflow_cfs) |
| Issue time t | The moment a forecast is made (08:00 PKT); it may only use data published before t |
| Lead time | How many days ahead a forecast looks (lead 1 = tomorrow) |
| Persistence | The reference forecast 'tomorrow equals the last known day' |
| pNSE | Persistence Nash-Sutcliffe efficiency: 0 = as good as persistence, 1 = perfect |
| WAPDA / FFC / PMD-FFD | Water and Power Development Authority / Federal Flood Commission / Pakistan Meteorological Department Flood Forecasting Division |
| GloFAS, IMERG | Global Flood Awareness System (modelled flow); NASA satellite rainfall |
| Shall / should | 'Shall' marks a mandatory requirement; 'should' marks a desirable one |

## 1.4 References

- ISO/IEC/IEEE 29148:2018, Systems and software engineering: Life cycle processes, Requirements engineering.

- Darya Software Design Specification (SDS) v1.0, December 2026.

- Project documents: docs/ARCHITECTURE.md, docs/FLOW.md, docs/DATA.md, docs/DECISIONS.md, docs/PROGRESS.md.

- Federal Flood Commission annual flood reports (2014 to 2023) and flood classification thresholds.

## 1.5 Document overview

Section 2 describes the product as a whole. Section 3 lists external interfaces. Section 4 gives the functional requirements by feature, with use cases. Section 5 gives non-functional requirements with measurable fit criteria. Section 6 covers data requirements, and Section 7 shows how every requirement is verified.

# 2. Overall description

## 2.1 Product perspective

Darya is a new, self-contained system. It does not replace any agency system: it reads data that WAPDA, FFC, PMD, Copernicus and NASA already publish, and it never writes back to them. Figure 1 shows the system boundary, the external data sources and the actors.

![](media/srs/image01.png)

Figure 1. Context diagram: Darya, its data sources and its users

## 2.2 Product functions

- **Ingest:**  collect each source on its cadence, keep the raw file unchanged, validate, flag and load it.

- **Keep the twin:**  hold the river graph and a versioned state for every node and reach.

- **Map water:**  measure water and flood area per reach from Sentinel-1 radar passes.

- **Forecast:**  predict flow 1 to 3 days ahead with an 80% uncertainty range.

- **Assess risk:**  convert forecasts into FFC flood categories with reasons, and raise alerts.

- **Serve and show:**  expose everything through a REST API and a web map dashboard.

- **Evaluate:**  score every model against persistence with pass bars written before each run.

## 2.3 User classes and characteristics

| User class | Characteristics | Main needs | Priority |
|---|---|---|---|
| Flood analyst / viewer | Knows the river and FFC categories; not a programmer; uses a browser | Where is risk rising, why, and how sure is the forecast | Primary |
| Researcher (project team) | Python and SQL skills; runs scripts and reads reports | Add data, freeze datasets, run and compare experiments | Primary |
| Scheduler (system) | Automated clock inside the deployment | Run collectors and the daily forecast on time | Secondary |
| Evaluation panel | Reviews results and documents | Clear, honest evidence that requirements are met | Secondary |

## 2.4 Operating environment

- **Server:**  one Linux host running Docker Compose with three containers (frontend, backend with jobs, database).

- **Backend:**  Python 3.14, FastAPI, SQLAlchemy; PostgreSQL with PostGIS.

- **Frontend:**  Next.js with MapLibre, Tailwind 4, TanStack Query and Recharts; current desktop browsers (Chrome, Edge, Firefox).

- **External services:**  Google Earth Engine for Sentinel-1; Copernicus CDS for GloFAS; NASA GES DISC for IMERG.

## 2.5 Design and implementation constraints

| Constraint | Requirement on the system |
|---|---|
| Native units | Flow in cusecs, level in feet, storage in MAF; every field name carries its unit |
| Time | Timestamps stored as timezone-aware UTC and displayed in PKT (UTC+5); daily values stored as a date |
| Provenance | Every observation records source, observed_on and ingested_at; raw files are never modified |
| No future leakage | Forecasts and backtests may only use data available at the forecast's issue time |
| Wording | No output may be phrased as an official flood warning |
| Cost | Free data sources only; one host; GPU time from the university or Colab |
| Decisions | Any new framework or service needs an ADR in docs/DECISIONS.md |

## 2.6 Assumptions and dependencies

- WAPDA daily sheets and FFC daily values for day d are available on the morning of day d+1. If an agency publishes later, forecast skill will be lower than measured in backtests.

- FFC flood thresholds (Low to Exceptional) remain as published in December 2026.

- Google Earth Engine, Copernicus CDS and NASA GES DISC stay free for research use.

- Dam and barrage releases are operator decisions outside Darya's control; Darya treats them as observations.

# 3. External interface requirements

## 3.1 User interfaces

| ID | Screen | Requirement |
|---|---|---|
| UI-01 | Map | Shall show reaches coloured by FFC category and nodes with their latest values |
| UI-02 | River schematic | Shall show the 21-node graph upstream to downstream with the same colours as the map |
| UI-03 | Reach / station panel | Shall show current values, a threshold staff, the 3-day forecast with its uncertainty band, the reasons for the category and data freshness |
| UI-04 | Day slider | Shall move from past days, through today, to three days ahead |
| UI-05 | Results page | Shall show real experiment scores against persistence |
| UI-06 | Sources page | Shall list every dataset with its coverage and last update |
| UI-07 | All screens | Shall mark modelled values differently from measured ones, and reaches without data as 'Not assessed'; times shown in PKT |

## 3.2 Software interfaces (data sources)

| Source | Interface | Format | Cadence |
|---|---|---|---|
| WAPDA Hydel Synopsis | Daily workbook download | Excel, one sheet per day | Daily |
| FFC reports | Annual flood report PDFs | PDF tables (some scanned) | Yearly |
| PMD rainfall | Station spreadsheets | Excel | Archive (1981-2015) |
| GloFAS v4.0 | Copernicus CDS API | NetCDF grid | Daily |
| GPM IMERG Late | NASA GES DISC | HDF5 / NetCDF grid | Every 30 min, used daily |
| Sentinel-1 SAR | Google Earth Engine API | Calibrated backscatter images | Per pass (6 to 12 days) |

## 3.3 REST API interface

The backend shall expose a read-only REST API documented by OpenAPI at /openapi.json. All responses carry units in field names and UTC timestamps.

| Method and path | Returns | Used for |
|---|---|---|
| GET /timeline | First and last day that can be shown | Day slider |
| GET /network | Nodes with flood limits; reaches with river paths | Map and schematic |
| GET /state?day= | Inflow, outflow, level per node (measured or modelled) | Panel values |
| GET /risk?day= | Category, forecast peak, range, reasons per reach | Reach colours, reach panel |
| GET /alerts?status=active&day= | Active alerts | Alert list |
| GET /water?day= | Latest satellite water per reach | Flood water on the map |
| GET /nodes/{id}/series?day= | 14 days of flow and rain, 3-day forecast | Panel charts |

## 3.4 Communication interfaces

All external calls and the dashboard use HTTPS. Credentials for Earth Engine, CDS and the database are read from environment variables and are never stored in the repository.

# 4. Functional requirements

Requirements are grouped by system feature. Priority: H = must have for the final demo, M = should have. Status is as of 16 December 2026.

## 4.1 Data ingestion

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-01 | Ingest WAPDA daily dam sheets into a validated table | H | Per-day sheets only; dates read the same whether serial, text or datetime | Done |
| FR-02 | Ingest FFC daily flows and annual peaks for 19 nodes | H | FFC's own dates kept; values cross-checked against annual peaks | Done |
| FR-03 | Ingest PMD rainfall, GloFAS discharge and IMERG rainfall | H | One row per node or station per day, unit in the field name | Done |
| FR-05 | Flag suspicious values without deleting them | H | Out-of-range, odd digit grouping and impossible dates are flagged or rejected, never silently changed | Done |

## 4.2 Satellite water mapping

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-04 | Compute water and flood area per reach from Sentinel-1 | M | Water, normal water and flood area (km2) with coverage per reach and pass | Done |

## 4.3 Twin state

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-13 | Keep every past twin state (append-only history) | H | A state for any past day can be read back exactly as it was | Planned (M4) |

## 4.4 Forecasting

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-06 | Build model inputs as of issue time t with no future data | H | No input value is observed or published at or after t (tested) | Done |
| FR-07 | Forecast flow 1 to 3 days ahead at every measured node | H | Leave-one-season-out pNSE above 0 at most measured nodes | Done (experiments) |
| FR-08 | Give each forecast an 80% interval with checked coverage | H | Coverage reported on all days and on flood days | Done (experiments) |

## 4.5 Risk and alerts

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-09 | Map forecasts to FFC flood categories with reasons | H | Category matches published FFC thresholds; at least one reason shown | In progress |
| FR-10 | Raise and close alerts by simple rules | M | Alert opens on a category crossing or fast rise, closes when it ends | Planned (M4) |

## 4.6 API and dashboard

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-11 | Serve state, risk, alerts and series through a REST API | H | Endpoints in Section 3.3 return units and UTC timestamps | Planned (M4) |
| FR-12 | Show the map, schematic, reach panel and day slider | H | Screens UI-01 to UI-07 work on live data | Done (sample data) |

## 4.7 Evaluation

| ID | Requirement (the system shall...) | Pri. | Acceptance criterion | Status |
|---|---|---|---|---|
| FR-14 | Report every experiment against persistence on a leaderboard | H | Each result has a pass bar written before the run and a 95% interval | Done |

## 4.8 Use cases

![](media/srs/image02.png)

Figure 2. Use case diagram

### UC-01  View flood risk for a reach

| Field | Description |
|---|---|
| Actor | Flood analyst |
| Requirements | FR-09, FR-11, FR-12 |
| Precondition | Dashboard is running and today's forecast exists |
| Main flow | 1. Analyst opens the map.  2. System shows reaches coloured by FFC category.  3. Analyst selects a reach.  4. System shows current values, category, reasons and the 3-day forecast with its range. |
| Alternative flow | No forecast for the reach: the panel shows 'Not assessed' and the last measured values. |

### UC-02  Move through time

| Field | Description |
|---|---|
| Actor | Flood analyst |
| Requirements | FR-12, FR-13 |
| Precondition | At least one past state is stored |
| Main flow | 1. Analyst drags the day slider to a past day.  2. System shows the twin state exactly as it was on that day.  3. Analyst drags to a future day.  4. System shows forecast values, styled as modelled. |
| Alternative flow | Day outside the stored range: the slider stops at the first or last available day. |

### UC-03  Load new data

| Field | Description |
|---|---|
| Actor | Scheduler / Researcher |
| Requirements | FR-01 to FR-05 |
| Precondition | Source is reachable |
| Main flow | 1. Collector downloads the new file and stores it unchanged.  2. Parser and validator turn it into flagged records.  3. Loader replaces only this source's rows.  4. Twin writes a new state version. |
| Alternative flow | Source unreachable or file unreadable: the run is logged as failed and the previous data stays in place. |

### UC-04  Run the daily forecast

| Field | Description |
|---|---|
| Actor | Scheduler |
| Requirements | FR-06 to FR-10 |
| Precondition | Issue time t has passed (08:00 PKT) |
| Main flow | 1. System builds inputs as of t.  2. Models forecast leads 1 to 3 with intervals.  3. Risk module assigns categories and reasons.  4. Alert rules open or close alerts. |
| Alternative flow | Missing inputs at a node: the forecast falls back to persistence and is marked as such. |

### UC-05  Run an experiment

| Field | Description |
|---|---|
| Actor | Researcher |
| Requirements | FR-06, FR-14 |
| Precondition | A frozen dataset and a config with a pass bar exist |
| Main flow | 1. Researcher runs the experiment script.  2. System trains and scores models leave-one-season-out.  3. System writes results and a bootstrap interval.  4. Leaderboard and report are updated. |
| Alternative flow | Config has no pass bar: the run is refused. |

# 5. Non-functional requirements

| ID | Quality | Requirement | Fit criterion | Verified by |
|---|---|---|---|---|
| NFR-01 | Correctness | No forecast or backtest may use data published after its issue time | 0 future values in any input window | TC-07, TC-08, TC-09 |
| NFR-02 | Transparency | Every displayed value shows its unit, timestamp and whether it is measured or modelled | 100% of API fields carry a unit; UI styles modelled values | TC-12, TC-13, review |
| NFR-03 | Reproducibility | Experiments read a frozen, hashed dataset and a config written before the run | Re-running an experiment gives identical scores | Hash check, re-run |
| NFR-04 | Performance | Dashboard pages respond within 2 s on the planned single host | 95% of page loads under 2 s | Load test (M5) |
| NFR-05 | Maintainability | One module per concern; tests mirror the app layout (ADR-008) | Fast test suite passes on every change | pytest, Vitest |
| NFR-06 | Safety of wording | No output is phrased as an official flood warning | 0 occurrences in UI text, alerts and docs | Text review |

Security and privacy: Darya holds no personal data. Secrets live only in environment variables, the dashboard is read-only, and raw data under data/ is never modified or committed to the repository.

# 6. Data requirements

## 6.1 Required datasets

| Source | Provides | Coverage | Loaded |
|---|---|---|---|
| WAPDA Hydel Synopsis | Dam level, inflow, outflow | 6 sites, daily, Jul 2022 to Oct 2026 | 7,668 rows |
| FFC annual reports | Daily inflow/outflow, level | 19 nodes, Jul to Oct 2014-18, 2020-23 | 20,237 rows |
| FFC peak tables | Yearly peak flow and date | 19 nodes, 2010 to 2025 | 302 rows |
| PMD rainfall | Daily gauge rain (mm) | 120 stations, 1981 to 2015 | 651,552 rows |
| GloFAS v4.0 | Modelled discharge (m3/s) | 21 nodes, 2015 to Nov 2026 | 91,182 rows |
| GPM IMERG Late | Catchment rainfall (mm) | 21 nodes, 2015 to Nov 2026 | 91,266 rows |
| Sentinel-1 SAR | Water and flood area (km2) | 20 reaches, Jun to Oct 2022-26 | 4,245 rows |

## 6.2 Data quality rules

- **DR-01:**  Only WAPDA per-day sheets shall be parsed; 'Summary' and 'Monthly' sheets are ignored.

- **DR-02:**  Suspicious values shall be kept and flagged; cleaning happens only in derived tables.

- **DR-03:**  Re-running a loader shall replace only that source's rows (idempotent loads).

- **DR-04:**  Every stored observation shall carry source, observed_on and ingested_at.

- **DR-05:**  Experiments shall read a frozen, hashed copy of the as-of dataset.

## 6.3 Flood categories

Risk categories shall match the Federal Flood Commission's published thresholds (flow in cusecs at or above which each category starts). Sites without published thresholds use the normal range for that time of year.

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

# 7. Verification and traceability

## 7.1 Verification methods

- **Test (T):**  automated unit and integration tests (pytest, Vitest) with fixtures.

- **Experiment (E):**  backtests against persistence with pass bars written before the run and 95% block-bootstrap intervals.

- **Demonstration (D):**  the requirement is shown working in the dashboard at the final demo.

- **Review (R):**  documents, UI text and code are inspected by another team member before merge.

## 7.2 Traceability matrix

| Requirement | Test cases | Method | Status |
|---|---|---|---|
| FR-01 | TC-01, TC-02, TC-14 | T | Verified |
| FR-02 | TC-03 | T | Verified |
| FR-03 | TC-04, TC-05 | T | Verified |
| FR-04 | TC-06 | T | Verified |
| FR-05 | TC-02, TC-03, TC-04, TC-05 | T | Verified |
| FR-06 | TC-07, TC-08 | T | Verified |
| FR-07 | FFC benchmark leaderboard | E | Verified at 13 to 16 of 19 nodes |
| FR-08 | TC-09, interval coverage experiment | T, E | Partly: 69 to 74% on flood days |
| FR-09 | TC-11 | T, D | In progress |
| FR-10 | Alert rule tests (to be written) | T, D | Planned (M4) |
| FR-11 | TC-13 | T | Planned (M4) |
| FR-12 | TC-11, TC-12 | T, D | Verified on sample data |
| FR-13 | State replay test (to be written) | T | Planned (M4) |
| FR-14 | TC-10 | T, E | Verified |

## 7.3 Test cases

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

## 7.4 Acceptance criteria for the final demo

- All 'H' functional requirements are verified by their method in Section 7.2.

- The fast automated test suites pass (currently 388 backend and 9 frontend tests).

- The dashboard runs on live data from the API, not sample data.

- Forecast skill and interval coverage are reported honestly, including requirements that are only partly met.
