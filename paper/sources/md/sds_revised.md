<!-- Converted from sds_revised.docx. The original .docx is in ../docx/. -->

**Software Design Specification**

**Darya: A Digital Twin of the Indus River System**

Flood monitoring, short-range forecasting and what-if scenarios

| Project | Darya (Final Year Design Project) |
|---|---|
| Team | M. Ali Mubashir, Rohail Najmi, Hasaan Hameed |
| Supervisor | Dr. Ayesha Maqbool |
| Department | School of Electrical Engineering and Computer Science (SEECS), NUST-H12, Islamabad. |
| Submitted for | FYDP Mid Defence |
| Date | 17 December 2026 |

Darya is a research prototype made by students. It is not an official flood warning service. In Pakistan, the official flood warnings are issued by PMD's Flood Forecasting Division, NDMA and the PDMAs.

**Table of Contents**

**List of Figures**

**List of Tables**

# 1. Introduction

## 1.1 Purpose

This document explains **how**  Darya is built. The SRS (version 2.0) says what Darya must do. This document shows the parts of the system, how they fit together, how the data is stored, how each part works inside, and what the screens look like. It also links every design part back to the SRS requirements, so that it can be checked nothing has been missed.

It is written for our supervisor and the evaluation panel, for our own team as a guide while we build, and for anyone who continues this project later.

## 1.2 Scope

The design covers the whole system that is described in the SRS: data collection, the twin store, forecasting, alerts, replay, what-if scenarios, the API, the dashboard and administration. Some of it is already built and some of it is still planned. Every design part is marked with one of three statuses:

- **Built:**  the code exists on our main branch and it runs on real data.

- **From experiments:**  the method works in our experiment code and has test results, but it has not been moved into the main app as of yet.

- **Planned:**  designed here, not built yet.

The design does not cover official warnings, public alerts or damage estimates, because these are out of scope in the SRS (SRS Section 1.2.3).

## 1.3 Definitions, Acronyms and Abbreviations

We use the same terms as the SRS (SRS Section 1.3). The extra terms for the design are:

Table : Design terms

| Term | Meaning |
|---|---|
| Collector | The code which brings one data source into Darya: download, save the original, read, check, and load. |
| Component | A part of the system that has one job and a clear boundary, like the forecast service or the API. |
| Container | A packaged, isolated program that runs the same way on any machine (Docker). |
| Migration | A versioned script that changes the database structure (we use Alembic). |
| ORM | Object-relational mapper: code that turns database rows into Python objects (we use SQLAlchemy). |
| Input fingerprint (hash) | A short code that is worked out from a set of data. If the data changes the code also changes, so we can prove which data a forecast used. |
| Run | One execution of the forecast and alert steps for a single issue time, either live or replay. |
| Muskingum routing | A standard way of working out how a flood wave moves and flattens as it travels down a river stretch [8]. |

## 1.4 References

1.  IEEE Std 1016-1998, IEEE Recommended Practice for Software Design Descriptions (and IEEE Std 1016-2009).

2.  Darya team, Software Requirements Specification, version 2.0, Dec 2026.

3.  Darya team, docs/ARCHITECTURE.md, FLOW.md, DATA.md and DECISIONS.md (ADR-001 to ADR-052), Dec 2026.

4.  Darya team, apps/frontend/DESIGN.md (dashboard design system) and apps/frontend/README.md (API contract), Dec 2026.

5.  Darya team, Build plan (15 Dec 2026) and experiment reports (Dec 2026).

6.  J. E. Nash and J. V. Sutcliffe, 'River flow forecasting through conceptual models part I,' Journal of Hydrology, vol. 10, no. 3, pp. 282-290, 1970.

7.  M. Zaffran et al., 'Adaptive conformal predictions for time series,' in Proc. ICML, 2022.

8.  G. T. McCarthy, 'The unit hydrograph and flood routing,' U.S. Army Corps of Engineers, 1938.

9.  N. Otsu, 'A threshold selection method from gray-level histograms,' IEEE Trans. Systems, Man, and Cybernetics, vol. 9, no. 1, pp. 62-66, 1979.

10.  S. Harrigan et al., 'GloFAS-ERA5 operational global river discharge reanalysis 1979-present,' Earth System Science Data, vol. 12, pp. 2043-2060, 2020.

11.  J. Seibert and M. Vis, 'Teaching hydrological modeling with a user-friendly catchment-runoff-model software package,' HESS, vol. 16, pp. 3315-3325, 2012 (HBV model).

## 1.5 How this document is organised

Section 2 gives a short overview of the system and the goals which shaped the design. Section 3 shows the architecture: the main parts, how they are deployed, and why we chose this design. Section 4 describes the data, that is the database tables and what each field means. Section 5 goes through each component in detail. Section 6 shows the screens. Section 7 maps every SRS requirement to the part of the design that meets it.

# 2. System Overview

Darya is a digital twin of the Indus river system: a computer copy of 21 river sites and the 20 river stretches between them, which is kept up to date from real data (Figure 1). Every morning it forecasts the river flow at the sites measured by WAPDA, works out the chance of reaching each flood level, and raises alerts for the analysts. Users can look at any day in the past, and planners can test 'what if' changes, such as a sudden release from a dam upstream.

![](media/sds_revised/image01.png)

Figure : The river network Darya models

## 2.1 Design goals

These goals come from the quality requirements in the SRS. Most of our design choices were driven by them.

Table : Design goals and where they come from

| Goal | What it means for the design | SRS source |
|---|---|---|
| No future data | Every value records when it arrived. All model inputs are built 'as of' the forecast time. | C-03, NFR-SCI-01 |
| Nothing is lost or hidden | Original files are never changed. Bad values are flagged, not fixed. Results are only added and never overwritten. | C-02, FR-ING-08, DB-05 |
| Every result can be traced | Each forecast, alert and scenario stores its model version and an input fingerprint. | FR-FC-08, FR-AUD-01 |
| Simple and cheap to run | Daily batch jobs on one small server. No streaming, and no GPU needed for the daily runs. | C-11, NFR-PER-01 |
| Easy to extend | One collector and one table per source. Each module has one job. | NFR-MNT-01, 02 |
| Clearly not an official warning | Labels and disclaimers are built into the API responses and the screens, and not added later. | C-01, LEG-01 |

## 2.2 What is built today

Table : Status of each part of the system (Dec 2026)

| Part | Status | Notes |
|---|---|---|
| Data collection (8 sources) | Built | Run by hand from the command line. 278 automated tests. |
| Database (12 tables, PostGIS) | Built | About one million rows, on Supabase. |
| River graph (21 sites, 20 stretches) | Built | Stretch shapes built from HydroRIVERS. |
| Forecast models, gap filler, ranges, alert rule | From experiments | Tested on past monsoons; to be moved into the app. |
| Dashboard (map, panels, slider, results, sources) | Built | Runs on sample data until the API exists. |
| API, scheduler, twin versions, scenario engine, admin | Planned | Releases R2 to R5 in the SRS. |

# 3. System Architecture

## 3.1 Architectural design

Darya uses a **layered architecture** . Every layer has one job and it only talks to the layer next to it (Figure 2). Data comes in at the top through collectors, is stored in one database, is turned into forecasts, alerts and scenario results by the analysis services, and then reaches the users through the API and the dashboard. The dashboard never reads the database directly.

![](media/sds_revised/image02.png)

Figure : Darya's layers

Figure 3 shows the same system as UML components along with the main connections between them. All backend components are Python modules inside a single FastAPI service. They share one database, but each one writes only to its own tables.

![](media/sds_revised/image03.png)

Figure : Component diagram

Table : Components and their jobs

| Component | Its one job | Status | SRS features |
|---|---|---|---|
| Ingestion | Bring each source in, check it and load it, one collector per source. | Built | F1 |
| Twin | Keep the river graph, versioned state and flood levels; answer 'what did we know at time t'. | Partly built | F2 |
| Forecast | Build the inputs as of the forecast time, fill missing gauges, and forecast flow with a range. | From experiments | F4 |
| Risk and alerts | Work out flood-level chances, run the on/off alert rule, raise GloFAS watches. | From experiments | F4, F5 |
| Scenario engine | Apply a what-if change and route it downstream. | Planned | F7 |
| API | Serve all results as JSON; check logins and roles; accept uploads. | Planned | F3, F6, F8 |
| Dashboard | Show the map, panels, charts, scenarios and admin pages. | Built (sample data) | F3, F5, F6, F7 |
| Scheduler | Start collectors and the 08:00 PKT run on time. | Planned | F1, F4 |

### 3.1.1 Deployment

Darya runs as three Docker containers on one Linux server: the dashboard, the backend (API, scheduler and daily jobs) and the database (Figure 4). Satellite processing happens in Google Earth Engine, so the server never has to download images. During development, the backend uses a hosted Supabase database in place of the database container.

![](media/sds_revised/image04.png)

Figure : Deployment diagram

### 3.1.2 How the design meets the quality requirements

Table : Quality requirements and the design choices that meet them

| Requirement | Design response |
|---|---|
| Speed (NFR-PER-01 to 06) | Models are trained offline; the daily run only loads them and predicts, which takes a few seconds on a CPU. The API reads precomputed results rather than computing on request. Indexes on site and date. The dashboard caches the responses with TanStack Query, so moving the slider back is instant. |
| Reliability (NFR-REL-01 to 04) | Each collector runs on its own, so a single failure does not stop the others. Loaders replace only their own rows, so re-runs are safe. A failed run leaves the last good results in place. The original files let us rebuild any table. |
| Security (NFR-SEC-01 to 08) | Roles are checked on the server for every request. Keys are only kept in environment variables. Uploads are checked for size and type and parsed outside the request. The ORM builds all of the SQL. |
| Maintainability (NFR-MNT-01 to 05) | One module per job, one table per source, tests which mirror the folder layout, and ADRs for every decision. |
| Scientific quality (NFR-SCI-01 to 08) | The as-of builder and the leakage tests stop future data from getting in. The model registry refuses models that do not pass the acceptance rule. Replay uses the same code as the live run. |
| Usability and accessibility (NFR-USE-01 to 05) | A design system with checked colour contrast; flood levels shown with shape and text, not just colour; units and dates on every value. |

## 3.2 Decomposition description

The code lives in one repository with two apps: apps/backend (Python) and apps/frontend (Next.js). Figure 5 shows the backend packages and which ones depend on which. Dependencies only point in one direction: the API uses the services, the services use the twin and models, and nothing uses the API.

![](media/sds_revised/image05.png)

Figure : Backend package diagram

The next three diagrams show how the parts work together in the most important flows: the daily forecast run (Figure 6), uploading a WAPDA sheet (Figure 7) and running a scenario (Figure 8).

![](media/sds_revised/image06.png)

Figure : Sequence diagram: the daily forecast run

![](media/sds_revised/image07.png)

Figure : Sequence diagram: uploading a WAPDA sheet (UC-24)

![](media/sds_revised/image08.png)

Figure : Sequence diagram: running a scenario (UC-16)

## 3.3 Design rationale

These are the main design decisions, the options that we compared, and the reasons for our choices. Each one is recorded as an ADR in docs/DECISIONS.md.

Table : Key design decisions

| Decision | Options we compared | What we chose and why |
|---|---|---|
| How results are produced | Streaming (update on every new value) or daily batch | Daily batch at 08:00 PKT, plus a re-run when a late sheet arrives. Our sources update once a day at most, and batch is simpler and cheaper. |
| How sources are stored (ADR-019) | One shared observations table, or one table per source | One table per source. The sources measure different things with different keys and quirks; having one table for each keeps them clear. |
| How we avoid future data | Filter by observation date, or record when each value arrived | Record 'available_at' for each value and build the inputs from it. Observation date alone hides late arrivals, which our tests showed matter a lot. |
| Forecast model (CH-02) | Graph neural network, LSTM, LightGBM, physics model, ridge, kernel ridge | Ridge, kernel ridge at three targets, and 'repeat the last release' at Mangla. Only these beat the simple baselines in both test years. |
| Scenario routing | HEC-RAS (full hydraulic model), GloFAS, Muskingum routing | Muskingum. It is simple, fast enough for 30-second scenarios, explainable, and it can be tuned on FFC barrage data. HEC-RAS needs river cross-sections which we don't have. |
| Alert rule | Alert when the forecast crosses a level; wait for two days in a row (EFAS style); on/off with a gap | On/off with a gap. In our replay tests it caught more floods earlier and with less false alarms. |
| Satellite processing (ADR-027) | Download images and process them ourselves, or Google Earth Engine | Earth Engine. No downloads, no large disk, and the processing runs on Google's servers. |
| Map shapes (ADR-026) | Plain PostgreSQL with coordinates, or PostGIS | PostGIS. It answers map questions such as 'which stretches does this image cover' directly. |
| Backend (ADR-001, 009) | Django, Flask, FastAPI | FastAPI with async database access. Our data and models are in Python, and FastAPI documents the API for us automatically. |
| Dashboard (ADR-002, 010) | Leaflet, Mapbox, MapLibre | Next.js with MapLibre. Free, fast vector maps with no API key. |
| Results storage | Overwrite results, or keep every version | Keep every version (append only). This is what makes replay and audits possible. |

# 4. Data Design

## 4.1 Data description

Darya keeps data in three places:

- **Original files**  (data/<source>/raw): every downloaded file, exactly as it was received. They are never edited and never committed to git.

- **The database**  (PostgreSQL with PostGIS): cleaned values, map shapes, and every result that Darya produces.

- **Model files**  (outside git): trained models, each one saved with its settings, training-data fingerprint and code version.

All database tables follow the same rules:

- Every number column has its unit in its name, for example inflow_cfs, level_ft, rainfall_mm, flood_area_km2.

- Daily report values are stored as dates (observed_on). Exact times are stored in UTC (ingested_at, acquired_at).

- Every source row keeps its source file and its position (sheet, page or row), so that it can be traced back.

- Problems are stored as a list of flags in a flags column. Values are never changed to hide a problem.

- A unique key on site, date and source stops duplicates when the data is reloaded.

Figure 9 shows the tables which are already built. Figure 10 shows the tables that we will add for forecasts, alerts, scenarios and users.

![](media/sds_revised/image09.png)

Figure : Database tables already built (entity-relationship diagram)

![](media/sds_revised/image10.png)

Figure : Planned tables for results, alerts, scenarios and users

## 4.2 Data dictionary

The tables below list the fields of each table. 'PK' is the primary key and 'FK' a foreign key (a link to another table). The common fields (flags, source_file, ingested_at) are explained once, at the end.

Table : nodes and reaches (built)

| Table.field | Type | Meaning |
|---|---|---|
| nodes.id (PK) | text | Fixed site ID, for example tarbela, ghazi_barotha |
| nodes.name, river | text | Display name and river |
| nodes.lat, lon | number | Approximate location (about 0.05°) |
| nodes.type, has_wapda | text, yes/no | Planned: dam, barrage, headworks or gauge; measured by WAPDA |
| reaches.id (PK) | text | '<upstream>_<downstream>', for example chashma_taunsa |
| reaches.upstream_node_id, downstream_node_id (FK) | text | The two sites the stretch connects |
| reaches.ends_at | text | 'node', or 'confluence' where a side river joins a bigger one first |
| reaches.length_km, strip_area_km2, buffer_km | number | Stretch length, strip area and strip half-width |
| reaches.centerline, strip | PostGIS shape | River line and the strip polygon around it |

Table : River flow tables (built)

| Table.field | Type | Meaning |
|---|---|---|
| daily_observations.node_id, observed_on, source | text, date, text | WAPDA site, report date, source name (unique together) |
| daily_observations.level_ft | number | Reservoir or pond level (feet) |
| daily_observations.inflow_cfs | number | Inflow (cusecs) |
| daily_observations.outflow_total_cfs (+ turbine, other) | number | Total outflow and its parts (cusecs). The total is the trusted value. |
| daily_observations.irrigation_indent_raw | text | Irrigation demand exactly as written |
| daily_observations.sheet | text | Excel sheet the row came from |
| ffc_daily_flows.node_id, observed_on | text, date | Site and date as printed by FFC (unique together) |
| ffc_daily_flows.reading_time | time | Reading time (PKT) when printed, for example 06:00 |
| ffc_daily_flows.level_ft, inflow_cfs, outflow_cfs | number | Level, upstream and downstream flow |
| ffc_daily_flows.page | number | PDF page the value came from |
| ffc_annual_peaks.node_id, year | text, number | Site and year (unique together) |
| ffc_annual_peaks.peak_cfs, peak_on | number, date | Highest flow of the year and its date |
| ffc_annual_peaks.peak_raw, date_raw, report_edition | text | Values exactly as printed, and which report |
| glofas_discharge.node_id, observed_on, system_version | text, date, text | Site, UTC day, GloFAS version (unique together) |
| glofas_discharge.discharge_m3s | number | Modelled daily mean flow (m³/s; ×35.3147 for cusecs) |
| glofas_discharge.product_type | text | 'consolidated' (final) or 'intermediate' (recent) |

Table : Rainfall and satellite tables (built)

| Table.field | Type | Meaning |
|---|---|---|
| imerg_rainfall.node_id, observed_on, run | text, date, text | Site, UTC day, IMERG run (unique together) |
| imerg_rainfall.catchment_rainfall_mm | number | Average rain over all land draining to the site |
| imerg_rainfall.local_rainfall_mm | number | Average rain over the land between this site and the next ones upstream |
| rain_stations.id (PK), name, pmd_name | text | Station ID, readable name, name as PMD writes it |
| rain_stations.lat, lon, province, basin | number, text | Approximate location; 'indus' or 'outside' |
| pmd_rainfall.station_id, observed_on | text, date | Station and PMD rainfall day (unique together) |
| pmd_rainfall.rainfall_mm, rainfall_raw | number, text | Rain in mm, and the cell exactly as written |
| pmd_rainfall.sheet_row | number | Excel row, to trace the value back |
| rain_station_nodes.station_id, node_id, area_type | text | Which site's catchment ('full') or local area ('local') the station's rain flows into |
| sentinel1_scenes.scene_id (PK) | text | Satellite image ID |
| sentinel1_scenes.platform, acquired_at, orbit_direction, footprint | text, time, text, shape | Satellite, UTC time, pass direction, image outline |
| sentinel1_reach_water.reach_id, pass_id | text | Stretch and satellite pass (unique together) |
| sentinel1_reach_water.covered_fraction | number | Share of the stretch the pass saw (0 to 1) |
| sentinel1_reach_water.water_area_km2 | number | All water seen, including the normal river |
| sentinel1_reach_water.permanent_water_km2 | number | Normal river (water at least 10 months a year) |
| sentinel1_reach_water.flood_area_km2 | number | Water outside the normal river |
| sentinel1_reach_water.threshold_db, method_version | number, text | Water cut-off used, and method version (for example edge_otsu_v1) |

Table : Planned tables

| Table | Main fields | Used by |
|---|---|---|
| thresholds | node_id, level (low to exceptional), value_cfs, source, retrieved_on, version | Risk, dashboard staff |
| observation_availability | source, row reference, observed_on, available_at, is_estimated | As-of builder |
| freshness | source, last_observed_on, last_available_at, last_run_status | Status page, badge |
| forecast_runs | issue_time, mode (live or replay), git_commit, data_hash, status, duration_s | Run log |
| forecasts | run_id, node_id, variable, lead_days, median_cfs, q10_cfs, q90_cfs, p_low, p_medium, model_version, input_hash | Forecast chart, risk |
| alerts, alert_log | Alert state per site and level; every change with chances, p, inputs and freshness | Alert list and history |
| watches | node_id, day, glofas_cfs, model_climate_limit | Watch layer |
| scenarios, scenario_results | Inputs, base-data fingerprint, model versions; per-site peak, timing, level and difference | Scenario workspace |
| model_versions | target, lead_days, file path, settings, data hash, scores, active | Model registry |
| users | email, role, alert_p | Logins and roles |

Table : Common fields and quality flags

| Field or flag | Meaning |
|---|---|
| flags | A list of short codes describing problems found while checking. Models skip flagged values. |
| source_file | The original file the row came from. |
| ingested_at | When the row was loaded (UTC). |
| Example WAPDA flags | suspect (a likely typo), date_fixed (the sheet date was corrected using a clear rule), from_last_year_column (filled from the 'same day last year' column). |
| Example FFC flags | date_from_row_order (the printed date was mistyped, so the row order was used). |
| Example PMD flags | extreme_rainfall, negative_value, duplicate_month. |

# 5. Component Design

This section describes each component: what goes in, what comes out, and how it works on the inside.

## 5.1 Ingestion (collectors)

**Status: Built.**  Every source has its own folder under app/ingest with the same steps: download (or read the file), save the original, read it into rows, check and flag, and load. Each step is a separate module so that it can be tested on its own. Every collector has a command (python -m scripts.ingest_<source>) with a --dry-run option which writes a review file instead of loading.

Table : Collector modules for each source

| Source | Read | Check | Load into |
|---|---|---|---|
| WAPDA | sheet_finder (find daily sheets, skip Summary and Monthly), sheet_parser | cleaning (typos, dates, totals; back-fill from last year's column) | daily_observations |
| FFC | daily_flow_parser (pdfplumber), peaks_reader (hand-typed CSV), site_names | daily_flow_cleaning, cleaning | ffc_daily_flows, ffc_annual_peaks |
| PMD | sheet_parser (station-month rows to days), station_names | cleaning (blanks, markers, extremes) | rain_stations, pmd_rainfall |
| GloFAS | request_builder, file_downloader, grid_reader (each site's grid cell) | cleaning | glofas_discharge |
| IMERG | request_builder, file_downloader, catchment_averager | cleaning | imerg_rainfall |
| Sentinel-1 | earth_engine_reader, pass_grouper, water_threshold (edge Otsu [9], -16 dB fallback) | cleaning | sentinel1_scenes, sentinel1_reach_water |
| HydroRIVERS | reach_builder (10 km strips) | - | reaches |

**Planned changes (release R2):**  each loader will also write the time when each value became available into observation_availability, and update the freshness table. The scheduler will call the same functions as the commands, so there is just one code path.

## 5.2 Twin and the as-of builder

**Status: Partly built**  (graph and shapes built; versions and as-of queries from the experiments).

The twin keeps the river graph and answers a single question: what did we know at time t? The **as-of builder**  does this for the models. Given an issue time (08:00 PKT on day T), it collects every value whose available_at is at or before that time, and nothing else. The rules we used in our experiments are: WAPDA up to day T-1, IMERG up to T-2 and GloFAS up to T-5. The builder also produces a fingerprint of the data that it used.

A check runs after every build: if any value arrived after the issue time, the run stops with an error. This is the same check as in our 28 leakage tests (NFR-SCI-01).

## 5.3 Forecast

**Status: From experiments.**  Figure 11 shows the classes. The ForecastRunService runs the steps in order: build the inputs, fill the gaps, pick the active model for each target and lead time, predict, and add the range and flood chances (Figure 12).

![](media/sds_revised/image11.png)

Figure : Class diagram: forecast component

![](media/sds_revised/image12.png)

Figure : Activity diagram: the daily run

Table : How each forecast step works

| Step | How it works |
|---|---|
| Inputs | For each target, the change in log flow from day T-1 is predicted. The inputs are the last 3 days of the same flow, the matching inflow or outflow, the reservoir level, the upstream measured outflows, and the time of year. Only values that are available by 08:00 are used. |
| Fill-first (GapFiller) | If a WAPDA reading is missing, a small neural network (MLP) or SVR estimates it from the other WAPDA gauges, the site's own GloFAS flow, rainfall and temperature. The value is then marked is_estimated. It is never used at a site which has never had a gauge. |
| RidgeForecaster | Linear regression with a penalty that keeps the weights small. The penalty is chosen on earlier years only. One model for each target and lead time. |
| KernelRidgeForecaster | The same inputs, but with an RBF kernel so that it can learn curves, for example that outflow equals inflow when Tarbela is nearly full. It is used only for Chashma outflow (1 day ahead) and Tarbela outflow (3 and 7 days ahead). |
| HoldLastForecaster | Repeats the last measured release. Used for Mangla outflow. |
| IntervalCalibrator | Turns each forecast into a range (q10 to q90) based on the model's past errors, and widens or narrows it every day depending on how often the recent ranges missed (adaptive conformal [7]). Its state is stored, so it carries over from one day to the next. |
| ExceedanceCalculator | Works out the chance that the flow reaches the Low or Medium level from the forecast range. Medium can never be more likely than Low. |
| ModelRegistry | Stores each trained model with its settings, data fingerprint, code version and scores. A model can only be switched on if it passes the acceptance rule (NFR-SCI-02). |

**Training.**  Models are trained offline, once after each monsoon, using only earlier years. The daily run only loads them and predicts, so it is fast and does not need a GPU.

## 5.4 Risk and alerts

**Status: From experiments.**  Figure 14 (left side) shows the alert classes, and the on/off rule is shown in Figure 13.

![](media/sds_revised/image13.png)

Figure : State diagram: the on/off alert rule

1.  For each measured site and level (Low, Medium), take the highest chance over the next 3 days.

2.  Apply the on/off rule using yesterday's state: switch on if the chance is above p; once it is on, stay on until it drops to p/2 or below. p defaults to 0.1.

3.  Medium can only be on while Low is on.

4.  If an input was late, keep the state and add an 'inputs late' tag in its place.

5.  Every change writes a single alert_log row: old and new state, chances for each day ahead, p, model version, input fingerprint and input freshness.

6.  At barrages without gauges, GlofasWatch compares the GloFAS flow with a limit adjusted for the bias of GloFAS (the GloFAS value which is passed as often as the real Low level is passed at measured sites). It only gives Low-level watches, and they are always labelled 'modelled'.

Each analyst can choose their own p (UC-11). The server stores the alerts using the default p, and the dashboard redraws them for the analyst's own setting from the stored chances.

## 5.5 Scenario engine

**Status: Planned.**  Figure 14 (right side) shows the classes. A scenario works on a copy of the twin and it never touches live data.

![](media/sds_revised/image14.png)

Figure : Class diagram: alerts and scenario engine

1.  **Check the request.**  ScenarioSpec.validate() rejects negative flows, durations outside 1 to 30 days and more than 10 days of simulation, and it asks for confirmation when a peak is over three times the highest flow ever recorded at that site (FR-SCN-13).

2.  **Build the baseline.**  Read the flows of each site as of the start day. For future days, use Darya's forecasts where they exist and hold the last value everywhere else.

3.  **Apply the change.**  The Perturbation for the chosen type changes the baseline: ReleaseSurge and BoundarySurge add a flow curve at one site; ReleasePlan replaces the outflow of a dam; HeavyRain runs the HBV model [11] for the upper Indus; GaugeOutage hides gauges and reruns the forecast.

4.  **Route downstream.**  Walk the river graph from upstream to downstream. For each stretch, MuskingumRouter turns the inflow curve into an outflow curve. Side inflow from GloFAS is added along the way, and flows are added together where rivers meet.

5.  **Summarise.**  For every site downstream, work out the peak, when it arrives, when the change first arrives (more than 5% above baseline), the highest flood level and the difference from the baseline.

6.  **Save.**  Store the result along with its inputs, base-data fingerprint and model versions, labelled 'hypothetical scenario, modelled'.

**Muskingum routing.**  For a single stretch with travel time K and weighting X, and a time step Δt, the outflow at the next step is:

O₂ = C₀·I₂ + C₁·I₁ + C₂·O₁, where C₀ = (Δt − 2KX) / D, C₁ = (Δt + 2KX) / D, C₂ = (2K(1−X) − Δt) / D, and D = 2K(1−X) + Δt.

I is the inflow and O is the outflow, at the start (1) and the end (2) of the step. The three weights always add up to 1. To keep the results stable we split every day into smaller steps so that 2KX ≤ Δt ≤ 2K(1−X). K and X for each stretch are tuned on FFC's daily flood-season flows (2014 to 2023), keeping some seasons aside for the acceptance test (NFR-SCI-06). Until a stretch has been tuned, it uses a default travel time and is flagged.

## 5.6 API

**Status: Planned.**  FastAPI serves JSON (and GeoJSON for the shapes) under /api. Every read request takes an optional 'day' or 'as_of' parameter, so the same endpoints serve both live views and replays. Response models are Pydantic classes; the OpenAPI description which they produce is the contract with the dashboard. The first eight endpoints below are the ones that the dashboard already expects (apps/frontend/README.md).

Table : API endpoints

| Request | Returns | Role | Use cases |
|---|---|---|---|
| GET /api/network | Sites (type, location, flood levels) and stretches (river path) | Viewer | UC-01 |
| GET /api/timeline | First and last day that can be shown | Viewer | UC-04 |
| GET /api/state?day= | Inflow, outflow and level per site, each marked measured or modelled | Viewer | UC-01, 02 |
| GET /api/risk?day= | Flood level per stretch, forecast peak, range and reasons | Viewer | UC-01, 08 |
| GET /api/alerts?status=active&day= | Active alerts | Viewer | UC-09 |
| GET /api/water?day= | Latest satellite pass per stretch | Viewer | UC-03 |
| GET /api/reaches/{id}/water?day= | Every pass up to that day | Viewer | UC-03 |
| GET /api/nodes/{id}/series?day= | 14 days of flow and rain, 3-day forecast with range, model, issue time | Viewer | UC-02, 05, 07 |
| GET /api/forecasts/{node_id} | Forecast, range and flood chances per day ahead | Viewer | UC-07, 08 |
| GET /api/alerts/history | Alert changes, filterable by site, level and date | Analyst | UC-10 |
| GET /api/watches?day= | GloFAS watches | Analyst | UC-12 |
| GET /api/status | Freshness per source, last runs, model versions | Viewer | UC-06, 30 |
| GET /api/results | Model scores by site, lead and year | Researcher | UC-14 |
| POST /api/scenarios; GET /api/scenarios/{id} | Run a scenario; read its result | Planner | UC-16 to 22 |
| POST /api/admin/wapda-upload | Upload and check a WAPDA workbook | Administrator | UC-24 |
| POST /api/admin/runs | Start a live or replay run | Administrator | UC-27 |
| PUT /api/admin/thresholds/{node_id} | Add a flood-level version | Administrator | UC-26 |

**Errors.**  The API uses standard status codes (400 bad input, 401 not logged in, 403 wrong role, 404 not found, 500 server error) along with a short JSON message. **Security.**  Every non-public request checks the role of the user on the server. Uploads are limited to .xls and .xlsx up to 20 MB, and they are parsed by the collector, not inside the request handler.

## 5.7 Dashboard

**Status: Built on sample data.**  The dashboard is a Next.js app. Only one folder, lib/api, talks to the backend; everything else gets its data through it. This means that switching from sample data to the real API is a one-line setting. The main parts are:

Table : Dashboard code structure

| Folder | What it holds |
|---|---|
| app/ | Pages (map, results, sources), the layout, and the design tokens (colours, fonts) |
| components/dashboard | The map page: resizable side rail, map, panel and day slider |
| components/map | The MapLibre map and site markers (drawn in the browser only) |
| components/schematic | The river line diagram in the side rail (also a keyboard-friendly way to navigate) |
| components/station, reach | Site panel (readings, flood-level staff, charts) and river stretch panel |
| components/charts | Flow and forecast chart with the range band; a small bar chart for rain and flood water |
| components/alerts, timeline, legend | Alert list, day slider, map key |
| components/layout | Header, menu, disclaimer bar, sample-data banner |
| lib/api | Response types, the fetch client, data hooks (TanStack Query) and sample data |
| lib/format, lib/risk | Units and PKT time formatting; flood levels, labels and colours |

**Planned additions:**  the scenario workspace, alert history and settings pages, the admin pages, and a login screen.

## 5.8 Scheduler and administration

**Status: Planned**  (the scheduler choice is still open, TBD-02 in the SRS). The scheduler runs inside the backend container. It starts each collector on its timetable (WAPDA every 30 minutes from 06:00 to 12:00 PKT, IMERG and GloFAS daily, Sentinel-1 every 6 hours) and the forecast run at 08:00 PKT. When a late WAPDA sheet is loaded, it starts a new run; the earlier run is kept as well. Admin pages call the same functions as the command-line scripts, so there is only one code path for every task.

# 6. Human Interface Design

## 6.1 Overview of the user interface

The dashboard is designed for an analyst who sits at a desk during the monsoon and needs to see in seconds where the river is in trouble, how bad it is, how sure the forecast is, and when it will happen. It should feel calm and exact, like a control-room diagram. The main ideas are:

- **Water is blue, danger is warm.**  Normal flow uses the river colour. Low to Exceptional use one warm colour scale which gets darker as the risk rises. There are no red-yellow-green traffic lights.

- **Colour is never the only signal.**  Flood levels also appear as text, shapes and labels.

- **Every value shows its unit and date,**  and the modelled values are labelled 'modelled'.

- **A river line diagram**  in the side rail shows the network from upstream to downstream, the same way IRSA and WAPDA draw it.

- **A flood-level staff,**  modelled on the painted gauge at a barrage, it shows where today's flow sits against the FFD levels.

- **A fixed disclaimer**  under the header says that Darya is not an official warning and links to PMD-FFD.

## 6.2 Screen images

The screenshots below are taken from the current dashboard (December 2026), running on sample data. The banner under the header says this; the flows, forecasts and alerts shown are made up for development, but the sites, river shapes and FFD levels are real.

![](media/sds_revised/image15.png)

Figure : Main map: alerts and river diagram on the left, map in the middle, day slider at the bottom

![](media/sds_revised/image16.png)

Figure : Site panel for Tarbela: flood level, readings, flood-level staff and forecast chart

![](media/sds_revised/image17.png)

Figure : River stretch panel for Sukkur to Kotri: risk, reasons and satellite flood water

![](media/sds_revised/image18.png)

Figure : Forecast results page: model scores against the simple baseline

![](media/sds_revised/image19.png)

Figure : Data and method page: sources and what we have collected

**Planned screens.**  The scenario workspace will have a form on the left (scenario type, site, start day, amount, duration and shape), the map in the middle coloured by the highest flood level that each site would reach, and a results panel with flow curves for the baseline and the scenario along with a table of peaks and arrival times. A 'hypothetical scenario' banner stays visible on every scenario screen. The admin pages will be simple tables and forms (uploads, flood levels, runs, models, users).

## 6.3 Screen objects and actions

Table : What users can do on each screen

| Screen object | What the user does | What happens | Use case |
|---|---|---|---|
| Site marker or name | Click | The site panel opens and the map centres on the site | UC-02 |
| River stretch | Click | The stretch panel opens with flood water and risk | UC-03 |
| Day slider and play button | Drag, or press play | Every view moves to that day, using only data known then | UC-04 |
| 'Show satellite flood water' box | Tick or untick | The flood water layer appears or disappears | UC-03 |
| Key | Open | Shows what the colours, shapes and dashed lines mean | UC-01 |
| Alert in the list | Click | Moves to the stretch and opens its panel | UC-09 |
| Panel close button | Click | Closes the panel and returns to the map | UC-02, 03 |
| Side rail edge | Drag | Resizes the rail | UC-01 |
| Menu: Map, Forecast results, Data and method | Click | Opens that page | UC-14, 15 |
| Scenario form (planned) | Fill in and run | The scenario runs and results appear | UC-16 to 22 |
| Alert settings (planned) | Change p | Alerts redraw for this user | UC-11 |
| Upload page (planned) | Choose file, confirm | Shows a summary, then loads the data | UC-24 |

# 7. Requirements Matrix

This table maps every group of SRS requirements to the part of the design that meets it and the section where it is described. Together with the SRS traceability matrix (SRS Section 4.3), it links each requirement to its design and to its tests.

Table : Requirements to design

| SRS requirements | Design part | Section | Status |
|---|---|---|---|
| FR-ING-01 to 11, 15 to 17 | Collectors (app/ingest), scripts | 5.1 | Built |
| FR-ING-12, 14 | observation_availability and freshness tables | 4.2, 5.1 | Planned |
| FR-ING-13 | Scheduler | 5.8 | Planned |
| FR-TWN-01, 02 | nodes, reaches tables; HydroRIVERS reach builder | 4.2, 5.1 | Built |
| FR-TWN-03 to 07 | Twin component, thresholds table, append-only results | 4.2, 5.2 | Planned |
| FR-MON-01 to 12, UI-01 to 07, UI-10 | Dashboard components | 5.7, 6 | Built (sample data) |
| FR-FC-01 to 06, 09, 10 | Forecast component (as-of builder, gap filler, forecasters) | 5.2, 5.3 | From experiments |
| FR-FC-07, 08 | ForecastRunService, forecast_runs and forecasts tables | 4.2, 5.3, 5.8 | Planned |
| FR-RSK-01 to 03 | IntervalCalibrator, ExceedanceCalculator | 5.3 | From experiments |
| FR-RSK-04 to 06 | Risk reasons, dashboard labels | 5.4, 6 | Planned |
| FR-ALR-01, 06, 09 | AlertStateMachine, GlofasWatch | 5.4 | From experiments |
| FR-ALR-02 to 05, 07, 08, 10 | AlertEngine, alerts and alert_log tables, alert screens | 4.2, 5.4, 6 | Planned |
| FR-RPL-01, 02, 04 to 06 | Run service in replay mode, results page, leakage check | 5.2, 5.3, 6 | From experiments |
| FR-RPL-03 | 'as_of' / 'day' on every API read | 5.6 | Planned |
| FR-SCN-01 to 14, UI-08, UI-09 | Scenario engine, Muskingum router, scenario tables and workspace | 4.2, 5.5, 6 | Planned |
| FR-ADM-01 to 07, FR-AUD-01 | Admin API, model registry, run log, status page | 5.3, 5.6, 5.8 | Planned |
| FR-ADM-08 | Command-line scripts | 5.1 | Built |
| DB-01 to 08 | Database rules and tables | 4 | Mostly built |
| NFR-PER, REL, SEC, MNT, POR, USE, PRV | Design responses | 3.1.2 | Mixed |
| NFR-SCI-01 to 08 | As-of builder, model registry, routing acceptance test | 5.2, 5.3, 5.5 | From experiments |
| LEG, ETH, SOC (SRS 3.7) | Labels in API responses and screens, alert log, neutral scenario wording | 5.4 to 5.6, 6 | Planned |

# Appendix A: Open Design Issues

Table : Design questions still open

| ID | Question | Affects |
|---|---|---|
| D-01 | Which scheduler to use: one built into the backend, or the cron of the server (SRS TBD-02). | 5.8 |
| D-02 | How users log in: our own accounts or an outside provider (SRS TBD-03). | 5.6 |
| D-03 | How to handle canal withdrawals at barrages in routing (SRS TBD-05). | 5.5 |
| D-04 | Whether to keep 'available_at' in one shared table or to add it to each source table. | 4.2, 5.2 |
| D-05 | Level-to-storage tables for Tarbela and Mangla, needed for the release-plan check (SRS TBD-04). | 5.5 |
