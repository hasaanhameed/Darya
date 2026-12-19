<!-- Converted from srs_revised.docx. The original .docx is in ../docx/. -->

**Software Requirements Specification**

**Darya: A Digital Twin of the Indus River System**

Flood monitoring, short-range forecasting and what-if scenarios

| Project | Darya (Final Year Design Project) |
|---|---|
| Team | M. Ali Mubashir, Rohail Najmi, Hasaan Hameed |
| Supervisor | Dr. Ayesha Maqbool |
| Department | School of Electrical Engineering and Computer Science (SEECS), NUST, Islamabad |
| Status | Submitted for the FYDP Mid Defence |
| Date | 16 December 2026 |

Darya is a research prototype made by students. It is not an official flood warning service. In Pakistan, the official flood warnings are issued by PMD's Flood Forecasting Division, NDMA and the PDMAs.

# Changes since the Project Proposal

The starting scope of Darya was set by our approved project proposal [23]. Table 1 lists what has changed since then and the reason for each change.

Table : Changes since the project proposal

| ID | What changed | Why |
|---|---|---|
| CH-01 | In the proposal, the twin was described as something that observes the river, forecasts it and gives warnings. Now Darya also tests how the river responds to a change, through what-if scenarios (UC-16 to UC-22). | A digital twin has to respond to changes in the system it copies [12], and planners need to see what a change like a sudden dam release would do further downstream. |
| CH-02 | The proposal had a graph neural network (GNN) as the main forecaster, compared against persistence, historical mean, regression and LSTM (a recurrent neural network). Darya now uses ridge regression, kernel ridge for three specific forecasts, and for Mangla's outflow it simply uses the last measured release (since dam operators set it). We have dropped the GNN. | In our December experiments, none of the deep learning or graph models beat simple ridge regression. Even a graph model that was given randomly connected sites did as well as the one given the real river network. Only kernel ridge was better than ridge, in each of the four WAPDA test years (its gain at Tarbela is still under review, TBD-12). |
| CH-03 | The proposal planned an uncertainty range and alerts based on simple threshold rules. Now the forecasts give a likely range and the chance of reaching each flood level, and alerts use separate switch-on and switch-off levels so that they do not flicker on and off from one day to the next. | When tested on past monsoons, the alert rule caught 85% of Low-level floods about 2.4 days ahead with 15% false alarms, compared to 32% for a single on/off threshold. |
| CH-04 | New, and not in the proposal: when a WAPDA gauge is missing, Darya first estimates the missing value using the other gauges and weather data, and only then forecasts ('fill-first'). | Our gap filler got a median NSE (an accuracy score where 1 is perfect) of 0.94 over the 6 WAPDA sites, against 0.69 for the standard gap-filling methods, and 0.75 over 19 FFC sites. |
| CH-05 | The proposal kept past twin states so that the models could be tested fairly. This has now become a user feature as well: any past day can be replayed exactly as it would of looked on that day. | We need this to test fairly, without using data which did not exist yet, and also for the demo. |
| CH-06 | The proposal planned to use PMD-FFD river data, and GloFAS flows from 2015 for training in case long gauge records could not be obtained. Darya now also loads WAPDA daily data (6 sites, from July 2022), FFC daily flows (2014 to 2023, except 2019), FFC yearly peaks (2010 to 2025) and PMD rainfall (1981 to 2015). | Long gauge records are still not available, and WAPDA covers only 6 of our 21 sites, and only from July 2022. |
| CH-07 | The proposal used Sentinel-1 water maps (first with an automatic brightness cut-off, Otsu's method, and then a U-Net deep-learning model) to forecast the flooded area. Now Sentinel-1 maps the flood water but it is not used as a forecast input; it runs on Google Earth Engine. The U-Net is postponed and Sentinel-2 is not used. | A review of our data sources (10 Nov 2026) along with our tests showed that satellite water area only improves the forecasts on two wide, braided (multi-channel) stretches of the river. |
| CH-08 | The proposal used all of PMD-FFD's flood categories as risk levels. Alerts now only cover the Low and Medium levels. | Only 5 days in WAPDA's data (from July 2022) reached High, so the higher levels cannot be tested by us. |

**Table of Contents**

# 1. Introduction

## 1.1 Purpose

This document describes what **Darya**  must do and how well it has to do it. Darya is a digital twin of Pakistan's Indus river system. Simply put, it is a computer copy of the river network which we keep updated with real data. It remembers every past state of the river, forecasts the river flow one to three days ahead, and lets the users try 'what if' scenarios.

It is written for:

- **The evaluation panel and our supervisor** , so they can check that the requirements are complete and testable.

- **Our team** , as the base for the design document (SDS), the code and the tests.

- **Anyone who continues the project later** , so that they know why each requirement exists.

- **Possible users**  such as flood analysts, researchers and water planners.

## 1.2 Scope

### 1.2.1 The problem

Floods on the Indus are the most damaging natural disaster in Pakistan. The 2022 floods affected about 33 million people, killed more than 1,700, and caused over USD 30 billion in damages and losses [14]. The official forecasts are issued by PMD's Flood Forecasting Division (PMD-FFD) and the Federal Flood Commission (FFC). However, the data behind them is spread over Excel sheets, PDF reports and websites from different agencies. It has gaps and typos, and the dates and reporting times of the sources do not match. Researchers and analysts outside these agencies do not have a single, open place where they can see what the river is doing, what will probably happen next, and how sure that forecast is.

Darya brings all this data together into one consistent picture of the river. That picture is then used for three things:

- **Monitoring:**  what is happening now.

- **Forecasting:**  what will probably happen in the next 1 to 3 days, and how uncertain it is.

- **Scenarios:**  what would happen if something changed, for example if a dam upstream suddenly released a lot more water.

### 1.2.2 What Darya will do

- Collect the data from WAPDA, FFC, PMD, PMD-FFD, GloFAS, GPM IMERG, Sentinel-1 and HydroRIVERS. Keep the original files untouched and flag bad values rather than quietly fixing them.

- Keep a map of the river as 21 sites (dams, barrages, headworks and one gauge) that are connected by 20 river stretches, with the latest state of each one and its full history.

- Forecast the daily flow at five of the six WAPDA sites, 1 to 3 days ahead (7 days for Tarbela's outflow). Every forecast comes with a likely range and the chance of crossing the Low and Medium flood levels which are published by PMD-FFD.

- Raise alerts for analysts, and at barrages that have no measured flow, a weaker 'watch' based on modelled (GloFAS) flow.

- Show everything on a web map with a day slider, site and river panels, rainfall, satellite flood water, and how recent each data source is.

- Replay any past day the way it would have looked on that day.

- Run what-if scenarios and show their effect at every site downstream.

### 1.2.3 What Darya will not do

- Issue official warnings or send alerts to the public. That job belongs to PMD-FFD, NDMA and the PDMAs. Everything shown by Darya is labelled as research output.

- Predict the decisions of dam operators. Darya only assumes that a dam keeps releasing the amount it released last.

- Alert on the High, Very High and Exceptional flood levels. There are not enough past events to test these.

- Estimate the damage to people, buildings or crops. We do not have data on those.

- Model glaciers, or name or blame any country or party in the scenarios.

### 1.2.4 Objectives and how we will measure success

Table : Objectives and success criteria

| Objective | How we will know that it worked (tested on the 2025 and 2026 monsoons unless stated otherwise) |
|---|---|
| O1. One reliable data store | All 8 sources are loaded. Every row records its source, date and load time. Loading the same data twice does not create duplicates. |
| O2. Forecasts that beat simple baselines | At the main river sites, the forecasts beat the simple forecast 'tomorrow's flow equals today's' for 1 to 3 days ahead. The overall forecast error (CRPS) is at most 95% of the error of a 'tomorrow equals today' forecast with a range (we reached 90%). |
| O3. Realistic uncertainty | The 80% range contains the real value on 70% to 90% of monsoon days. Users are told that the range is less reliable on flood days. |
| O4. Useful alerts | At least 80% of Low-level floods get alerted at least 1 day ahead, around 2 days ahead on average, with at most 20% false alarms. |
| O5. A live twin you can explore | The map loads in 3 seconds or less. Any day since July 2022 can be replayed. Every number shows its unit, date and source. |
| O6. What-if scenarios | A 10-day scenario for the whole network runs in 30 seconds or less. Before the scenarios lose their 'experimental' label, the simulated flows must match past FFC records with an NSE of 0.6 or more (1 is perfect). |

## 1.3 Definitions, Acronyms and Abbreviations

Table : Definitions and acronyms

| Term | Meaning |
|---|---|
| Alert | A notice in Darya that a site will probably reach an FFD flood level. It is shown only to analysts and it is not an official warning. |
| As-of / available_at | The time when Darya first had a value. A forecast or replay for a given morning uses only the values Darya had by that morning. |
| Barrage / headworks | A low gated wall across a river which raises the water a little to feed canals. Headworks are the older or smaller barrages. |
| Boundary site | A site at the top end of the modelled network where water enters it (for example Tarbela, Warsak, Mangla, Marala, Balloki, Sulemanki). |
| CRPS | Continuous ranked probability score: an error score for a forecast which gives a range and not just one number. Lower is better. |
| Cusecs (cfs) | Cubic feet per second, the unit WAPDA, FFC and FFD use for river flow. |
| Digital twin | A computer copy of a real system which is updated from real data and is used to understand, predict and test changes [12]. |
| FFD flood levels | The Low, Medium, High, Very High and Exceptional flow limits published by PMD-FFD for each site (Appendix C). |
| Fill-first | Estimating a missing gauge reading from other gauges before forecasting. |
| GloFAS | Global Flood Awareness System (Copernicus). It gives computer-modelled river flow. [6] |
| IMERG | NASA's rainfall estimates from satellites. |
| Node (site) | A point on the river: a dam, barrage, headworks or gauge. |
| NSE | Nash-Sutcliffe efficiency [10]: how well the estimated flows match the measured ones. 1 is perfect; 0 means no better than always guessing the average flow. |
| On/off alert rule | An alert switches on when the flood chance goes above a set value p (default 0.1), and switches off only when it falls to p/2 or lower. This gap stops the alerts from flickering. (Technical name: hysteresis.) |
| PKT | Pakistan time (UTC+5). Darya stores times in UTC and shows them in PKT. |
| Reach | The stretch of river between two sites. Darya stores it as a strip which is 10 km wide on each side of the river. |
| Twin state | The latest known values for a site or reach, each one with its date. Every update is kept as a new version. |
| Watch | A weaker flag at a barrage with no measured flow, which is raised when the GloFAS modelled flow passes the GloFAS equivalent of the Low level. |
| ADR | Architecture Decision Record, our log of design decisions (docs/DECISIONS.md). |
| FFC / PMD-FFD | Federal Flood Commission / Pakistan Meteorological Department, Flood Forecasting Division. |
| NDMA / PDMA | National / Provincial Disaster Management Authority. |
| UC / FR / NFR | Use case / functional requirement / non-functional requirement. |
| WAPDA | Water and Power Development Authority. |
| Persistence | The simplest forecast: tomorrow's flow equals today's. Every forecast model must beat it. |
| Skill over persistence | How much better a model is than persistence: 1 minus (the model's squared error divided by persistence's squared error). 0 = no better than persistence, 1 = perfect, below 0 = worse. |
| 80% range | A low and a high value which should contain the real flow on 8 days out of 10. |
| Flood event | One or more days in a row at or above the FFD Low level of a site. |
| False alarm | An alert after which no flood event follows. |
| Braided river | A wide and shallow river that splits into many channels, so its water area grows with its flow. |
| MAF / SVR / HBV | Million acre-feet (storage) / support vector regression (a machine-learning model) / a standard model that turns rain and snowmelt into river flow [21]. |
| MVS / SDS | Minimum viable system (Appendix E) / software design specification. |

## 1.4 References

1.  IEEE Std 830-1998, IEEE Recommended Practice for Software Requirements Specifications.

2.  ISO/IEC/IEEE 29148:2018, Systems and software engineering: Requirements engineering.

3.  Darya team, docs/ARCHITECTURE.md, FLOW.md, DATA.md and DECISIONS.md (ADR-001 to ADR-052), Dec 2026.

4.  Darya team, Build plan (15 Dec 2026) and experiment reports (Rounds 1 to 6, runs that estimate unmeasured sites and test newer methods, Dec 2026).

5.  S. Harrigan et al., 'GloFAS-ERA5 operational global river discharge reanalysis 1979-present,' Earth System Science Data, vol. 12, pp. 2043-2060, 2020.

6.  L. Alfieri et al., 'GloFAS: global ensemble streamflow forecasting and flood early warning,' Hydrology and Earth System Sciences, vol. 17, pp. 1161-1175, 2013.

7.  G. J. Huffman et al., GPM IMERG Algorithm Theoretical Basis Document, NASA.

8.  R. Torres et al., 'GMES Sentinel-1 mission,' Remote Sensing of Environment, vol. 120, pp. 9-24, 2012.

9.  J.-F. Pekel et al., 'High-resolution mapping of global surface water and its long-term changes,' Nature, vol. 540, pp. 418-422, 2016.

10.  J. E. Nash and J. V. Sutcliffe, 'River flow forecasting through conceptual models part I,' Journal of Hydrology, vol. 10, no. 3, pp. 282-290, 1970.

11.  N. Otsu, 'A threshold selection method from gray-level histograms,' IEEE Trans. Systems, Man, and Cybernetics, vol. 9, no. 1, pp. 62-66, 1979.

12.  M. Grieves and J. Vickers, 'Digital twin: Mitigating unpredictable, undesirable emergent behavior in complex systems,' in Transdisciplinary Perspectives on Complex Systems, Springer, 2017, pp. 85-113.

13.  B. Lehner and G. Grill, 'Global river hydrography and network routing,' Hydrological Processes, vol. 27, pp. 2171-2186, 2013.

14.  Government of Pakistan et al., Pakistan Floods 2022: Post-Disaster Needs Assessment, Oct 2022.

15.  M. Zaffran et al., 'Adaptive conformal predictions for time series,' in Proc. ICML, 2022.

16.  G. T. McCarthy, 'The unit hydrograph and flood routing,' U.S. Army Corps of Engineers, 1938 (Muskingum method).

17.  R. Hostache et al., 'Near-real-time assimilation of SAR-derived flood maps for improving flood forecasts,' Water Resources Research, vol. 54, 2018.

18.  PMD Flood Forecasting Division, Flood limits of major rivers, ffd.pmd.gov.pk, retrieved Oct 2026.

19.  Federal Flood Commission, Annual Flood Reports 2014-2023, ffc.gov.pk.

20.  WAPDA, Daily Hydel Operational Synopsis, Jul 2022 to Oct 2026 (shared with the project).

21.  J. Seibert and M. Vis, 'Teaching hydrological modeling with a user-friendly catchment-runoff-model software package,' HESS, vol. 16, pp. 3315-3325, 2012 (HBV model).

22.  W3C, Web Content Accessibility Guidelines (WCAG) 2.1, 2018.

23.  M. A. Mubashir, R. Najmi and H. Hameed, Darya: A Satellite-Driven Digital Twin for Real-Time Flood Monitoring and Prediction of Pakistani Water Bodies, Final Year Project proposal, SEECS, NUST, Islamabad, 2026.

## 1.5 How this document is organised

Section 2 gives the overall picture: how Darya fits in with other systems, its users and its limits. Section 3 lists the detailed requirements, and Section 4 explains how each of them is tested. The appendices list the open issues, the river sites, the flood levels, where the requirements came from, the MVS status and the progress of the project.

IDs use the following prefixes: FR and NFR (functional and quality requirements), UI, COM and DB (interface and database requirements), LEG, ETH and SOC (legal, ethical and social), UC (use cases), US (user stories), TC (test cases), C (constraints), A (assumptions), CH (changes), TBD (open issues), F1 to F8 (features), R0 to R5 (software releases) and S1 to S8 (sources). Every requirement has a priority (Must, Should or Could) and a status:

- **Implemented:**  working code on our main branch, which is run on real data.

- **Prototype:**  tested in our experiments, or built in the dashboard with sample data, but not connected end to end yet.

- **Planned:**  not built yet.

The Source column tells where each requirement came from: S1 supervisor reviews, S2 the proposal, S3 the data-source review of 10 Nov 2026, S4 our experiment results, S5 PMD-FFD's flood levels, S6 our own design decisions, S7 rules set by the data owners, and S8 the digital-twin concept [12] (Appendix D). Each use case is written in a brief form: its goal, what starts it, the main flow and the other flows. Use cases with a Should or Could priority only give their goal and alternative flows; their steps are in the requirements that they cover. Figures 6 and 9 show two use cases step by step.

# 2. Overall Description

## 2.1 Product Perspective

Darya is a new and standalone system. It does not replace the system of any agency. It reads their published or shared data and builds one consistent, versioned picture on top of it. Figure 1 shows the eight data sources which feed Darya and the four kinds of users.

![](media/srs_revised/image01.png)

Figure : System context: data sources and users

Internally Darya is built in layers, and each layer has one job (Figure 2). Collectors bring the data in. The database stores it. Analysis services turn it into forecasts, alerts and scenario results. The API serves these results and the dashboard displays them.

![](media/srs_revised/image02.png)

Figure : Darya's main layers

The river is stored as a directed graph, with arrows running from upstream to downstream (Figure 3). The 21 sites cover the Indus from Tarbela to Kotri, along with the Kabul, Jhelum, Chenab, Ravi and Sutlej rivers and Panjnad. WAPDA measures daily flow at only six of them: Tarbela, Ghazi Barotha, Jinnah, Chashma, Warsak and Mangla. The flood-season records of FFC cover 19 sites for 2014 to 2023 (except 2019).

![](media/srs_revised/image03.png)

Figure : Darya's river graph

### 2.1.1 System interfaces

Darya only reads from these systems. It never writes anything to them.

Table : External systems Darya reads from

| System | What we get | How | How often | Terms of use |
|---|---|---|---|---|
| WAPDA [20] | Reservoir level (ft), inflow and outflow (cfs), irrigation demand | Excel files (upload or command line) | Daily; we assume by 08:00 PKT the next day | Shared with us; research use only, raw files never shared |
| FFC reports [19] | Daily flood-season flows, yearly peaks | PDFs from ffc.gov.pk; typed by hand where the PDF text is scrambled | Yearly reports | Public documents; cited |
| PMD | Daily rainfall at weather stations (mm) | One Excel file | One-time load (1981-2015) | Shared with us; research use only, never shared |
| PMD-FFD [18] | Flood levels for each site | Website; we keep a versioned copy | When they change | Public; cited, versioned copy kept |
| Copernicus Early Warning Data Store (EWDS) [5] | GloFAS modelled flow (m³/s) | Download with the cdsapi Python tool | Daily, about 5 days late | Free and open; credit required |
| NASA GES DISC data archive [7] | IMERG daily rainfall (mm) | Harmony API | Daily, about 1 to 2 days late | Open data; citation requested |
| Google Earth Engine [8], [9] | Sentinel-1 radar images, JRC (EU Joint Research Centre) surface water map | earthengine-api (processed in the cloud) | Each satellite pass, usually every 4 days | Sentinel-1 free and open (Copernicus); JRC map free; credit required |
| HydroSHEDS [13] | River lines (HydroRIVERS) | File download | Once | Free; credit required |
| OpenFreeMap | Background map tiles | Web tiles, no key needed | When the map loads | OpenStreetMap data, Open Database Licence (ODbL); credit shown on the map |

### 2.1.2 User interfaces

Users work in a web dashboard that is built for desktop but also works on tablets. Its screens are the map, the site and river-stretch panels, the results, sources and scenario pages, and the admin pages. A bar at the top always says that Darya is a research prototype. The requirements are in Section 3.1.1.

### 2.1.3 Hardware interfaces

None. Darya does not connect to sensors. All the measured data comes as files or web data from the agencies which own it.

### 2.1.4 Software interfaces

Darya uses PostgreSQL with PostGIS, a Python FastAPI backend and a Next.js dashboard (Table 24). The backend publishes an OpenAPI description which the dashboard is built against (Section 3.1.3).

### 2.1.5 Communications interfaces

See Section 3.1.4. Darya does not send any e-mail, SMS or push messages; alerts only appear inside the dashboard.

### 2.1.6 Memory and storage

Darya runs on one Linux machine (4 CPU cores, 8 GB of RAM, about 200 GB of disk). The database holds around one million rows (Section 3.4), and the storage limit is set by NFR-PER-08. Satellite images are processed in Google Earth Engine and are never downloaded; we only store the results.

### 2.1.7 Operations

- **Every day:**  each collector runs on its own schedule. The forecast and alerts run at 08:00 PKT, and once again if the WAPDA sheet arrives late.

- **Any time:**  users browse the map, check the sites, replay past days and run scenarios.

- **Now and then (admin):**  load the historical data, rebuild the river graph, and retrain the models after each monsoon.

- **Backups:**  the database is backed up every day. Since we keep every original file, all the tables can be rebuilt from them.

### 2.1.8 Adapting to new sites

Adding a site or a data source only needs new graph entries, a collector, a table and an ADR (NFR-MNT-02). Flood levels are versioned, so if PMD-FFD makes a change it is stored as a new version (FR-TWN-06).

## 2.2 Product Functions

The work of Darya falls into eight features, each of which is described in Section 3.2: F1 data collection and quality, F2 the river network and twin state, F3 the monitoring dashboard, F4 forecasting, F5 alerts and watches, F6 replay and results, F7 what-if scenarios, and F8 administration. The use cases under each feature are listed in Section 3.2.

## 2.3 User Characteristics

We identified the users from the proposal, the feedback of our supervisor and our build plan. Figure 4 shows how they are related.

Table : Users and actors

| Actor | Who they are | What they know and need | How often |
|---|---|---|---|
| Viewer | Any signed-in user. All other human actors are also Viewers. | Basic web skills; wants a clear picture of the river today | Now and then |
| Flood Analyst | Staff at water, irrigation or disaster bodies, and NGOs (for research use) | Knows cusecs, barrages and flood levels; needs forecasts, flood chances and alerts which do not flicker on and off | Daily, June to October |
| Researcher | University researchers and students | Knows statistics and models; needs replay, fair scores and exports | Weekly |
| Scenario Planner | People planning for 'what if' events: reservoir operations, sudden inflows, emergency preparation | Water expert, not a programmer; needs simple forms and clear results | When needed |
| Administrator | A team member or host operator | Technical; runs data loads and manages flood levels, models and users | Daily checks |
| Scheduler | Darya's own timer (system actor) | Starts collectors and the daily run | Continuous |
| External data source | WAPDA, FFC, PMD, Copernicus, NASA, Google Earth Engine (system actor) | Provides data | Depends on source |

## 2.4 Constraints

Table : Constraints

| ID | Constraint | From |
|---|---|---|
| C-01 | Darya must never look like an official warning. Every screen, alert, export and scenario has a research-prototype label and links to PMD-FFD and NDMA. | S1 |
| C-02 | Original data files are never changed. Fixes go in separate tables, with a flag. | S6 |
| C-03 | No peeking into the future: a forecast or replay for a given morning only uses the data that existed by that morning. | S4 |
| C-04 | We keep the original units (cusecs, feet, MAF, mm) and put the unit into every field name. Units are converted in one place only. | S6 |
| C-05 | Times are stored in UTC and are shown in PKT. Daily reports are stored as dates. | S6 |
| C-06 | We only read WAPDA's daily sheets. Its 'Summary' and 'Monthly' sheets are unreliable. | S7 |
| C-07 | We follow the licence of each data source (Section 3.7). Raw WAPDA or PMD data is never shared by us. | S7 |
| C-08 | The tech stack is fixed by our ADRs. Any new framework or service will need a new ADR. | S6 |
| C-09 | Daily measured flow exists for only 6 of the 21 sites, from July 2022, plus FFC flood-season flows for 19 sites (2014 to 2023, except 2019). The requirements that need more data say so. | S3, S4 |
| C-10 | Scenarios use neutral wording: places are named by site, never by country or party. | S1 |
| C-11 | We are working on a student budget: one small server, free data and free cloud tiers. | S2 |

## 2.5 Assumptions and Dependencies

Table : Assumptions and dependencies

| ID | We assume | If this turns out wrong |
|---|---|---|
| A-01 | WAPDA's daily sheet is available by 08:00 PKT the next day. | Forecasts would be using older data. In our tests, a sheet that was one day late reduced the forecast accuracy more than any change of model did. The 'data as of' badge shows this to the users. |
| A-02 | Copernicus, NASA and Google Earth Engine stay free for research. | We would switch those collectors to other providers (CDSE, Planetary Computer). |
| A-03 | PMD-FFD's flood levels stay as published in Oct 2026. | We add a new version; no code changes. |
| A-04 | The FFC flood-season records are good enough for tuning how the scenario model moves water between barrages (routing). | The scenario results could be off. The scenario test (NFR-SCI-06) would fail, and the scenarios would remain labelled as experimental. |
| A-05 | FFD/WAPDA will reply to our request for daily gauge records going back to 2015. | Forecasts for the lower Indus and eastern rivers stay out of scope. |
| A-06 | Users have a recent browser and broadband. | The map may be slow on old devices. |
| A-07 | We get a Linux machine and some GPU time (university or Colab). | Training moves to CPU. Our models are light, so this is fine. |

## 2.6 Apportioning of Requirements

We deliver the requirements in releases which follow our milestones.

Table : Release plan

| Release | When | What it includes |
|---|---|---|
| R0 (done) | Oct to Dec 2026 | Data pipeline for 7 sources plus a copy of the FFD flood levels (run by hand), the river graph in PostGIS, the dashboard on sample data, and the experiments that picked the models. |
| R1 (mid-defence demo) | Dec 2026 | Forecasts, ranges, flood chances, alerts and the 'broken gauge' test (forecasting with a gauge's data hidden), shown from experiment replays on real data; the dashboard shown on sample data. |
| R2 | Jan 2027 | Data loading that records when each value became available, a data freshness table and a run log. Forecasts, gap filling and alerts are moved from experiment code into tested Darya code. |
| R3 | Feb 2027 | All API endpoints, dashboard connected to the API, replay mode, alert sensitivity setting. |
| R4 | Feb to Mar 2027 | Scenario engine and workspace, GloFAS watches, satellite flow estimate on braided river stretches. |
| R5 | Mar to Jun 2027 | Scheduler, logins and roles, admin pages, full evaluation, usability test, Docker Compose deployment. |
| Later | After Jun 2027 | Rain maps from a live PMD feed, U-Net water detection, routing that is corrected with satellite data [17], flood probability maps, and a public view. |

# 3. Specific Requirements

Every requirement in this section is written in a way that it can be tested. Functional requirements are grouped by feature (Section 3.2); the quality requirements follow in Sections 3.3 to 3.7.

## 3.1 External Interface Requirements

### 3.1.1 User interfaces

Table : User interface requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| UI-01 | Every page shall have a menu (Map, Results, Sources, Scenarios, Admin, depending on role) and a fixed bar saying 'Research prototype, not an official flood warning', with links to PMD-FFD and NDMA. | Must | Prototype | S1 |
| UI-02 | The map shall show the background map, river stretches, sites, a legend and layer switches (flood water, rain, watches). | Must | Prototype | S2 |
| UI-03 | Site markers shall show flood level with shape and text, not colour alone. Dams are squares, other sites circles. Modelled values have dashed outlines. | Must | Prototype | S6 |
| UI-04 | A day slider with play and pause shall run from the first day with data to 3 days ahead. | Must | Prototype | S2 |
| UI-05 | Side panels shall be resizable and shall not hide the map. | Should | Prototype | S6 |
| UI-06 | Charts shall show units on the axes, dates in PKT, the 80% range as a shaded band, and flood levels as labelled lines. | Must | Prototype | S5 |
| UI-07 | The scenario workspace shall have a form for each scenario type that checks values as they are typed, a run button, a progress bar, and a results view with map colours, flow curves and a comparison table. | Must | Planned | S8 |
| UI-08 | Every alert, watch and scenario result shall be labelled 'modelled' or 'hypothetical'. | Must | Planned | S1 |
| UI-09 | Problems (API down, no data, late data) shall be shown as clear messages, never as empty panels. | Must | Prototype | S6 |

### 3.1.2 Hardware interfaces

None (see Section 2.1.3).

### 3.1.3 Software interfaces

The backend offers a web API which the dashboard reads from. Every read request can take an optional 'as_of' date, so the same API serves both the live view and the replays. The endpoints are planned; the dashboard already expects them (apps/frontend/README.md).

Table : Planned API endpoints

| Request | Returns | Who can use it |
|---|---|---|
| GET /api/network | Sites (type, location, flood levels) and river stretches (shapes) | Viewer |
| GET /api/timeline | First and last day that can be shown | Viewer |
| GET /api/nodes/{id}/series | Measured and estimated values with units, source and flags | Viewer |
| GET /api/forecasts/{node_id} | Forecast, 80% range and flood chances for each day ahead | Viewer |
| GET /api/forecasts/latest | All forecasts from the latest run | Viewer |
| GET /api/alerts/active and /history | Current alerts and their change log | Analyst |
| GET /api/watches | GloFAS watches at barrages without gauges | Analyst |
| GET /api/reaches/{id}/water-area | Satellite flood area and flow estimate | Viewer |
| GET /api/rain/catchments | Catchment and local rain for each site | Viewer |
| GET /api/status | How fresh each source is, last run, model versions | Viewer |
| GET /api/results | Model scores by site, day ahead and year | Researcher |
| POST /api/scenarios, GET /api/scenarios/{id} | Run a scenario; read its result | Planner |
| POST /api/admin/wapda-upload | Upload a WAPDA workbook | Administrator |
| POST /api/admin/runs | Start a live or replay run | Administrator |
| PUT /api/admin/thresholds/{node_id} | Add a new version of a site's flood levels | Administrator |

Darya also uses the following outside services: Copernicus (cdsapi) for GloFAS, NASA Harmony for IMERG, Google Earth Engine for Sentinel-1 and the JRC water map, and PostgreSQL/PostGIS for the storage. Access keys come from environment variables.

### 3.1.4 Communications interfaces

- **COM-01:**  All the traffic between browsers and the server shall use HTTPS (TLS 1.2 or newer).

- **COM-02:**  The API shall send JSON or GeoJSON. Times shall be in UTC (ISO 8601), and the field names shall include units, for example outflow_cfs, level_ft, rain_mm.

- **COM-03:**  Collectors shall give up on a request after 120 seconds and shall retry up to 3 times.

- **COM-04:**  The API shall return the standard HTTP status codes with a short error message.

## 3.2 Functional Requirements

### 3.2.0 Use-case model

Figure 4 shows all the actors and the five groups of use cases. The 30 use cases are given under their features in Sections 3.2.1 to 3.2.8, each with its actor, priority and status. Flood Analysts, Researchers and Scenario Planners can do everything that a Viewer can do, plus their own tasks. The user stories behind the use cases are listed in Table 11.

![](media/srs_revised/image04.png)

Figure : Use-case overview: actors and use-case groups

Table : User stories (with acceptance criteria)

| ID | User story | Acceptance criteria |
|---|---|---|
| US-01 | As an administrator, I want to load each source using one command, so I can rebuild everything from the original files. | Running a collector twice gives the same number of rows. A dry run (a test run) writes a summary and loads nothing. |
| US-03 | As an analyst, I want suspicious values to be flagged instead of changed, so that I can decide whether to trust them. | Flags are visible in the dashboard, and the models skip flagged values. |
| US-04 | As a researcher, I want to see the river as it was known on any past morning, so my tests use no data which arrived later. | A query 'as of' a time never returns a value that arrived later. |
| US-05 | As an administrator, I want to add a site or a source without redesigning the system. | Adding a site is a data change and a database migration. No other module is changed. |
| US-06 | As a viewer, I want to see the status of every site on one map, so I can spot trouble quickly. | All 21 sites and 20 stretches appear. Flood levels are shown using shape and text as well as colour. |
| US-07 | As a viewer, I want every number to show its unit, date and source, so that I know how far to trust it. | No number appears without a unit and date. Modelled values are labelled. |
| US-11 | As an analyst, I want to know when a gauge was estimated, so I can be more careful about the forecast. | A 'gauge estimated' tag appears whenever fill-first was used. |
| US-12 | As a researcher, I want every forecast to say which model and data it used, so I can repeat it. | Every forecast stores its model version and a fingerprint (a short code that identifies the exact input data) of its inputs. |
| US-13 | As an analyst, I want alerts which do not keep flickering, so I can trust them. | In a replay of 66 flood events, the alerts switch on or off no more than 110 times (our tests gave 95). |
| US-16 | As a researcher, I want to replay the 2022 flood day by day, so I can see what Darya would have said at that time. | Any day from July 2022 can be replayed. A banner names the day. |
| US-17 | As an evaluator, I want the score of each model against simple methods, so I can judge how good it really is. | The results page shows scores for each site, day ahead and year. |
| US-19 | As a planner, I want to simulate a sudden inflow at a boundary site on the Chenab, Ravi or Sutlej, so I can judge the risk to the Punjab barrages and Panjnad. | Peaks and flood levels shown from Marala to Panjnad and below. |
| US-21 | As an analyst, I want to see how much a broken gauge hurts the forecast, so I can argue for better data sharing. | The forecast error is shown for the chosen days, with gaps filled by average values and by fill-first. |
| US-22 | As an administrator, I want to see which collector failed last night, so I can fix it before the morning run. | The status page highlights any source that missed its schedule. |

### 3.2.1 Feature F1: Data collection and quality

This feature collects every source, keeps the original files, checks each value, flags problems rather than hiding them, and stores clean rows with their units. Seven sources are loaded today, run by hand from the command line, and the FFD flood levels are kept as a file copy. Scheduling them and recording exactly when each value arrived is still left to do. Figure 5 shows what happens in a single collector run. **Priority: Must.**

![](media/srs_revised/image05.png)

Figure : Activity diagram: one data collection run

Table : Requirements: data collection and quality (F1)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-ING-01 | Darya shall read WAPDA's daily report workbooks, using only the daily sheets and ignoring the 'Summary' and 'Monthly' sheets. | Must | Implemented | S7 |
| FR-ING-02 | For each WAPDA site and day, Darya shall store reservoir level (ft), inflow and outflow (cfs) and irrigation demand, keyed by the report date. | Must | Implemented | S6 |
| FR-ING-03 | Darya shall read FFC's daily flood-season flows (July to October, 19 sites, 2014 to 2018 and 2020 to 2023) and FFC's yearly peaks (2010 to 2025), keeping FFC's own dates. | Must | Implemented | S3 |
| FR-ING-04 | Darya shall read PMD's daily station rainfall (1981 to 2015) and a list of stations. A blank cell means 'no reading', not zero. | Should | Implemented | S7 |
| FR-ING-05 | Darya shall read GloFAS v4.0 flow at the model grid square matching each site, always using the same GloFAS version. | Must | Implemented | S3 |
| FR-ING-06 | Darya shall read IMERG daily rainfall and average it over each site's whole catchment (the land that drains to it) and its local area. | Must | Implemented | S6 |
| FR-ING-07 | For each river stretch and satellite pass, Darya shall work out water area, normal river area and flood area (km²) from Sentinel-1 using Otsu's automatic brightness threshold [11], and record what share of the stretch the image covered. | Must | Implemented | S6 |
| FR-ING-08 | Darya shall save every downloaded file unchanged and never edit it. | Must | Implemented | S6 |
| FR-ING-09 | Every stored value shall record its source and version, the date it describes, when it was loaded, and its unit. | Must | Implemented | S6 |
| FR-ING-10 | Darya shall check dates, units, value ranges and totals (for example, total outflow equals flow through the power turbines plus other releases), and flag problems. It shall never drop a record silently. | Must | Implemented | S7 |
| FR-ING-11 | Loading the same data again shall replace that source's rows for that period and create no duplicates. | Must | Implemented | S6 |
| FR-ING-12 | For every value the models use, Darya shall record when it first became available (available_at). | Must | Prototype | S4 |
| FR-ING-13 | A scheduler shall run each collector on its own timetable: WAPDA every 30 minutes from 06:00 to 12:00 PKT, IMERG and GloFAS daily, Sentinel-1 every 6 hours. | Should | Planned | S4 |
| FR-ING-14 | Darya shall record, for each source, the latest date it has, when it last arrived, and whether the last run worked. | Must | Planned | S4 |
| FR-ING-15 | Each collector shall have a dry-run option that writes a summary and loads nothing. | Should | Implemented | S6 |
| FR-ING-16 | Downloads shall retry up to 3 times after a network error, then log the failure. | Should | Implemented | S6 |
| FR-ING-17 | Darya shall link each PMD rain station to the site catchments its rain flows into. | Should | Implemented | S6 |

**UC-23: Run scheduled data collection  (Scheduler, with External data source; Must, Implemented (run by hand), Planned (scheduled); covers FR-ING-01 to 14)**

**Goal:** Keep every source up to date without any manual work. **Starts when:** The scheduled time of the source comes round. The access keys are set up. **Main flow:** 1. Darya downloads the new data. 2. It saves the original file unchanged. 3. It reads, checks, flags and standardises the records. 4. It loads them, replacing only the rows of that source for that period. 5. It updates the data freshness record and the run log. **Alternative flows:** Source unreachable: try again up to 3 times, then log the failure and keep the last good data. Broken file: keep the file, log the error, and load nothing from it.

### 3.2.2 Feature F2: River network and twin state

The twin is a graph of sites and river stretches, and it keeps every past version of their state. This means that Darya can always answer 'what did we know on this morning?', which is what makes the replay and fair testing possible. The sites and stretches are already built; the versioned state and versioned flood levels are still to be done. The data model is shown in Section 3.4. **Priority: Must.**

Table : Requirements: river network and twin state (F2)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-TWN-01 | Darya shall store a directed graph of 21 sites and 20 river stretches running from upstream to downstream, each with a fixed ID (for example tarbela). | Must | Implemented | S2 |
| FR-TWN-02 | Each river stretch shall be stored as a map shape: a strip 10 km wide on each side of the river between its two sites. | Must | Implemented | S6 |
| FR-TWN-03 | Each site shall store its name, river, type (dam, barrage, headworks, gauge), location and whether WAPDA measures it. | Must | Prototype | S6 |
| FR-TWN-04 | Every update shall create a new version of the state. Old versions shall never be overwritten. | Must | Planned | S2 |
| FR-TWN-05 | Darya shall return the state 'as of' any time, using only values available by then. | Must | Prototype | S4 |
| FR-TWN-06 | Flood levels shall be stored per site with a version, source and date. Every result shall record which version it used. | Must | Planned | S5 |
| FR-TWN-07 | Each river stretch shall record whether it is braided and whether satellite data works there. | Should | Planned | S4 |

**UC-26: Update flood levels  (Administrator; Must, Planned; covers FR-ADM-03; FR-TWN-06)**

**Goal:** Keep the FFD flood levels up to date, with a record of every change. **Starts when:** PMD-FFD publishes new levels, or we find a mismatch. **Main flow:** 1. The administrator enters the new levels for a site, with their source and date. 2. Darya saves them as a new version and keeps the old ones. 3. From then on, new forecasts use and record the new version. **Alternative flows:** Levels which do not increase from Low to Exceptional are refused.

### 3.2.3 Feature F3: Monitoring dashboard

The dashboard is how people look at the twin: a map, a river diagram, site and river panels, rainfall, satellite flood water, a day slider and data freshness. It is already built and runs on sample data. It will get connected to the real API in release R3. Figure 6 shows what happens when a user clicks on a site. **Priority: Must.**

![](media/srs_revised/image06.png)

Figure : Sequence diagram: inspecting a site (UC-02)

Table : Requirements: monitoring dashboard (F3)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-MON-01 | Darya shall show a map with all sites and river stretches, coloured and labelled by their state on the chosen day. | Must | Prototype | S2 |
| FR-MON-02 | Darya shall show a simple line diagram of the river network, linked to the map. | Should | Prototype | S2 |
| FR-MON-03 | The site panel shall show the latest level (ft), inflow and outflow (cfs), with date, source and flags. | Must | Prototype | S2 |
| FR-MON-04 | The site panel shall show a dial chart comparing the current flow with the site's flood levels. | Must | Prototype | S5 |
| FR-MON-05 | The river stretch panel shall show water, normal river and flood area (km²) from the latest pass, with its date and coverage. Peak flood areas are shown as lower bounds, since a satellite pass can miss the actual peak. | Must | Prototype | S4 |
| FR-MON-06 | A day slider shall move from the first day with data to 3 days ahead, with play and pause. | Must | Prototype | S2 |
| FR-MON-07 | Darya shall show daily catchment and local rainfall (mm) for a site as bars. | Should | Prototype | S2 |
| FR-MON-08 | Sites without measurements shall be shown as 'not assessed'. Values from GloFAS shall be labelled 'modelled'. | Must | Prototype | S3 |
| FR-MON-09 | Times shall be stored in UTC and shown in PKT. | Must | Prototype | S6 |
| FR-MON-10 | A 'data as of' badge shall show how old the latest WAPDA sheet is, and turn amber if it is over a day old. | Must | Planned | S4 |
| FR-MON-11 | A sources page shall list every source with its coverage, latest date and status. | Should | Prototype | S3 |
| FR-MON-12 | A fixed bar shall say Darya is a research prototype, not an official warning, with links to PMD-FFD and NDMA. | Must | Prototype | S1 |

**UC-01: View the river map  (Viewer; Must, Prototype; covers FR-MON-01, 02, 08, 10, 12; FR-TWN-01)**

**Goal:** See every site and river stretch, and how each one is doing. **Starts when:** The user is signed in and opens the dashboard. **Main flow:** 1. Darya loads the 21 sites, 20 river stretches and the latest day that it can show. 2. It draws the map, colouring each site by its flood level, or marking it 'not assessed' or 'modelled'. 3. It shows the river diagram, the alert list and the 'data as of' badge. 4. The user zooms, pans or turns the layers on and off (rain, flood water, watches). **Alternative flows:** If the API is down, Darya says so and offers a retry. It never shows old data as current. If a site has no data for that day, it is marked 'not assessed' along with the reason.

**UC-02: Inspect a site  (Viewer; Must, Prototype; covers FR-MON-03, 04, 08; FR-FC-05)**

**Goal:** Read the measured and modelled values at one site and see how close it is to the flood levels. **Starts when:** The map is open. The user clicks on a site. **Main flow:** 1. Darya opens the site panel. 2. It shows the latest level (ft), inflow and outflow (cfs), with the date, source and any quality flags. 3. It draws a dial chart with the FFD flood levels of the site and the current flow. 4. If the site is forecast, it shows the forecast chart (UC-07). **Alternative flows:** If a value was estimated by fill-first, it is tagged 'gauge estimated'. If the site has no measurements, Darya shows GloFAS flow labelled as 'modelled', or 'not assessed'. If the site has no FFD levels, the dial shows the normal range for the season in its place.

**UC-03: Inspect a river stretch (flood water)  (Viewer; Must, Prototype; covers FR-MON-05; FR-ING-07)**

**Goal:** See how much land along a stretch of river is under water, compared to the normal river. **Starts when:** Satellite data exists for the stretch. The user clicks on it. **Main flow:** 1. Darya opens the stretch panel. 2. It shows the water area, normal river area and flood area (km²) from the latest satellite pass, with its date and how much of the stretch it covered. 3. It plots the flood area over the season. 4. On the two braided stretches below Jinnah and Chashma, it shows the flow estimated from the satellite as well. **Alternative flows:** If the pass covered less than 95% of the stretch, the values are marked as 'partial'. If there has been no pass for 24 days, it says 'no recent satellite pass'.

**UC-04: Move through time with the day slider  (Viewer; Must, Prototype; covers FR-MON-06; FR-RPL-03)**

**Goal:** Look at any day, from the start of the record up to three days ahead. **Starts when:** The map is open. The user drags the slider or presses play. **Main flow:** 1. Darya loads that day using only the data it had on that day. 2. The map, panels and alert list all update to that day. 3. Future days show forecasts, which are clearly labelled. 4. Play mode moves forward one day at a time until it is paused. **Alternative flows:** The slider stops at the first and the last days which have data.

**UC-05: View rainfall for a site's catchment  (Viewer; Should, Prototype; covers FR-MON-07; FR-ING-06)**

**Goal:** See how much rain fell on the land that drains into a site. **Alternative flows:** Days whose rain has not arrived yet are left empty and are marked 'not yet available'.

**UC-06: Check how fresh the data is  (Viewer; Must, Prototype; covers FR-MON-10, 11; FR-ING-14)**

**Goal:** Know how recent each data source is before trusting a view. **Starts when:** The user points at the 'data as of' badge or opens the sources page. **Main flow:** 1. Darya lists every source with its coverage, latest date, last load time and status. 2. The badge turns amber if the latest WAPDA sheet is more than one day old. **Alternative flows:** If a collector failed the last time, its row shows when, and the last good date.

### 3.2.4 Feature F4: Forecasting

Every morning Darya forecasts the daily flow at the WAPDA sites for the next 1 to 3 days (7 days for Tarbela outflow). Each forecast comes with an 80% range and the chance of reaching the FFD Low and Medium levels. We picked the model for each site through experiments. Every model was trained only on earlier years and tested on the later ones, and it had to beat the simpler model it would replace in both test years. The models work in our experiment code and they will be moved into Darya in release R2. Figure 7 shows the daily run. **Priority: Must.**

![](media/srs_revised/image07.png)

Figure : Activity diagram: the daily forecast and alert run

Table : Which model is used where, and why

| What is forecast | Model | Evidence from our experiments |
|---|---|---|
| Chashma outflow, 1 day ahead | Kernel ridge | Beat ridge in all four test years, by 0.14 to 0.36 in skill over persistence |
| Tarbela outflow, 3 and 7 days ahead | Kernel ridge | Beat ridge in all four WAPDA test years (2022, 2024, 2025, 2026), with most of the gain coming when Tarbela's reservoir was nearly full. It was not confirmed on the 2014 to 2023 (except 2019) FFC flood seasons, so it stays under review (TBD-12) |
| Other sites | Ridge regression using the flow of the site over the last 3 days, upstream flows, reservoir level and the time of year | Beat 'tomorrow equals today' for 1, 2 and 3 days ahead on the main river |
| Mangla outflow | Assume the last measured release continues (operators set releases) | Every model did worse than this in 2025 |
| Missing WAPDA gauge | Fill-first (a small neural network or SVR using the other gauges) | Median NSE 0.94 over the 6 WAPDA sites (0.70 to 0.98 across the sites), against 0.69 for standard gap-filling methods. On 19 FFC sites: 0.75 |
| Range and flood chances | Adaptive conformal intervals [15] (ranges adjusted daily from recent errors) | About 10% lower CRPS than 'tomorrow equals today' with a range; the real flow fell inside the 80% range on 74% to 79% of days (only 55% to 62% of the flood days) |
| Sites never measured | GloFAS, labelled 'modelled' | When trained on the 6 WAPDA sites, no learned model beat GloFAS at a site that was left out of training. A later test on 19 FFC sites found one that did (NSE 0.45 against GloFAS's -0.10), so this choice will be reviewed (TBD-11) |

Table : Requirements: forecasting (F4)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-FC-01 | Darya shall forecast at 08:00 PKT each day, using only data available by then. | Must | Prototype | S4 |
| FR-FC-02 | Darya shall forecast outflow at Tarbela, Warsak, Mangla, Jinnah and Chashma and inflow at Tarbela and Mangla, for 1 to 3 days ahead, plus 7 days for Tarbela outflow. | Must | Prototype | S4 |
| FR-FC-03 | Darya shall use kernel ridge for Chashma outflow (1 day) and Tarbela outflow (3 and 7 days), the last measured release for Mangla outflow, and ridge for the rest. | Must | Prototype | S4 |
| FR-FC-04 | Ghazi Barotha shall not be forecast, because WAPDA's 'inflow' figure there is the flow in the power-station channel, not the river. | Must | Prototype | S4 |
| FR-FC-05 | If a WAPDA input is missing, Darya shall estimate it with fill-first, mark it as estimated and show 'gauge estimated'. | Must | Prototype | S4 |
| FR-FC-06 | Darya shall not use a learned model at a site that has never been measured. It shall show GloFAS there, labelled 'modelled'. | Must | Prototype | S4 |
| FR-FC-07 | If a WAPDA sheet arrives late, Darya shall forecast again and keep the earlier forecast too. | Should | Planned | S4 |
| FR-FC-08 | Every forecast shall store its time, site, days ahead, model version, input fingerprint and how fresh each input was. | Must | Planned | S4 |
| FR-FC-09 | Models shall be trained only on past years, retrained once after each monsoon, and saved with their settings, data fingerprint and code version. | Should | Prototype | S4 |
| FR-FC-10 | The forecast chart shall show measured flow, the forecast, the 80% range and the flood-level lines. | Must | Prototype | S2 |
| FR-RSK-01 | Darya shall give a low, middle and high value (10th, 50th and 90th percentile) for each site and day ahead, adjusting the range each day based on recent errors. | Must | Prototype | S4 |
| FR-RSK-02 | Darya shall give the chance of reaching the Low and Medium levels for each site and day ahead. The Medium chance can never be higher than the Low chance. | Must | Prototype | S5 |
| FR-RSK-03 | Darya shall turn flows into flood levels (Normal to Exceptional) using the site's FFD levels, or the usual range for that time of year where there are none. | Must | Prototype | S5 |
| FR-RSK-04 | Each flood level shown shall list its main reasons, for example rising flow upstream, a nearly full reservoir, or heavy recent rain. | Should | Planned | S2 |
| FR-RSK-05 | High and higher levels shall be shown only as chances, marked 'not tested'. | Must | Planned | S4 |
| FR-RSK-06 | The dashboard shall say that the range is less reliable on flood days. | Must | Planned | S4 |

**UC-07: View a flow forecast with its range  (Flood Analyst; Must, Prototype; covers FR-FC-01 to 06, 10; FR-RSK-01, 06)**

**Goal:** See the expected flow for the coming days at a measured site, and how uncertain it is. **Starts when:** A forecast exists for the chosen day. The analyst opens the forecast chart of a site. **Main flow:** 1. Darya shows the measured flow for the past 30 days. 2. It shows the forecast (middle value) and the 80% range for 1 to 3 days ahead (and 7 days for Tarbela outflow). 3. It draws the FFD Low and Medium lines. 4. It shows which model was used, when the forecast was made and how fresh the inputs were. 5. It notes that the range is less reliable on flood days. **Alternative flows:** If an input gauge was estimated, the chart says 'gauge estimated'. If an input was late, the forecast says 'inputs late'. If the site is not forecast, only the measured or modelled flow is shown.

**UC-08: View the chance of each flood level  (Flood Analyst; Must, Prototype; covers FR-RSK-02 to 05)**

**Goal:** Know how likely it is for a site to reach the FFD Low or Medium level in the next three days, and why. **Starts when:** A forecast exists. The analyst opens the flood-chance view or points at a site. **Main flow:** 1. Darya shows the chance of reaching Low and Medium for each day ahead. 2. It shows the resulting flood level and the main reasons behind it. 3. For High and above, it shows the chance but marks it as 'not tested'. **Alternative flows:** If the site has no FFD levels, Darya uses the normal seasonal range and says so.

### 3.2.5 Feature F5: Alerts and watches

Alerts turn the flood chances into a few steady signals that analysts can review. For each site and level, an alert switches on when the highest chance over the next three days goes above a chosen threshold p (default 0.1), and it only switches off when the chance drops to p/2 or below (Figure 8). This gap stops the alerts from flickering on and off. When we replayed past monsoons, this rule caught 85% of 66 Low-level floods, on average 2.4 days ahead, with 15% false alarms. A single-threshold rule (with no separate switch-off level) caught 79%, with 32% false alarms. Barrages without gauges get a weaker 'watch' which is based on GloFAS. Priority: Must for alerts, Should for watches.

![](media/srs_revised/image08.png)

Figure : State diagram: how one alert switches on and off

Table : Requirements: alerts and watches (F5)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-ALR-01 | For each measured site and level (Low, Medium), an alert shall switch on when the highest chance over the next 3 days goes above p, and switch off when it is p/2 or below. | Must | Prototype | S4 |
| FR-ALR-02 | A Medium alert shall only be on while the Low alert for that site is on. | Should | Planned | S4 |
| FR-ALR-03 | p shall default to 0.1. Each analyst may set it between 0.05 and 0.5. | Should | Planned | S4 |
| FR-ALR-04 | Every alert change shall be logged with the site, level, old and new state, the chance for each day ahead, p, the forecast time, model version, input fingerprint and input freshness. | Must | Planned | S1 |
| FR-ALR-05 | Every alert shall give the chance and how many days ahead, say it is modelled and not an official warning, and link to PMD-FFD and NDMA. | Must | Planned | S1 |
| FR-ALR-06 | At barrages without gauges, Darya shall show a Low-level watch when GloFAS flow goes above the GloFAS equivalent of the Low level, as a dashed marker labelled 'modelled (GloFAS)'. | Should | Prototype | S4 |
| FR-ALR-07 | Late data shall not switch an alert off. The alert shall show 'inputs late' instead. | Should | Planned | S4 |
| FR-ALR-08 | Darya shall list active alerts linked to their sites, and an alert history that can be filtered by site, level and date. | Must | Prototype | S2 |
| FR-ALR-09 | Satellite rainfall (IMERG) shall not be used for alerts. In our tests it made alerts flicker more. | Should | Prototype | S4 |
| FR-ALR-10 | A replay shall start with all alerts off at the start of the replayed season. | Must | Planned | S4 |

**UC-09: Review active alerts  (Flood Analyst; Must, Prototype; covers FR-ALR-01, 05, 08)**

**Goal:** See which sites have an alert at the moment. **Starts when:** At least one forecast run has finished. The analyst opens the alert list. **Main flow:** 1. Darya lists the active alerts with site, level, highest chance, days ahead and when it switched on. 2. Each alert says that it is modelled and not an official warning, with links to PMD-FFD and NDMA. 3. Clicking on an alert moves the map to that site and opens its panel. **Alternative flows:** If there are no alerts, the list says so and shows when the last run had finished.

**UC-10: Review alert history  (Flood Analyst (also Researcher); Must, Planned; covers FR-ALR-04; FR-AUD-01)**

**Goal:** See when and why each alert switched on or off. **Starts when:** Past alerts exist. The analyst opens the alert history. **Main flow:** 1. The analyst filters by site, level and dates. 2. Darya lists every change with the flood chance for each day ahead, the setting p, the forecast time, the model version and how fresh the inputs were. 3. The analyst can open the forecast behind any change. **Alternative flows:** If nothing matches the filter, Darya says so.

**UC-11: Set alert sensitivity  (Flood Analyst; Should, Planned; covers FR-ALR-03)**

**Goal:** Make the alerts more or less sensitive, depending on how costly a missed flood is compared to a false alarm. **Alternative flows:** Values outside 0.05 to 0.5 are refused with a message.

**UC-12: View a modelled watch at a barrage without a gauge  (Flood Analyst; Should, Prototype; covers FR-ALR-06)**

**Goal:** Get an early sign of trouble at the barrages we have no measurements for (Taunsa, Guddu, Sukkur, Kotri and the Punjab barrages). **Alternative flows:** If the GloFAS value is more than 7 days old, the watch is greyed out.

### 3.2.6 Feature F6: Replay and results

Replay runs Darya for a past day as if it was that morning. Data that arrived later is hidden automatically. So the same feature gives us our tests, our defence demo, and a check that no future data leaks in. The results page shows how each model compares to simple methods. **Priority: Must for replay, Should for the results page.**

Table : Requirements: replay and results (F6)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-RPL-01 | Darya shall run everything for any past date by treating 08:00 PKT on that date as 'now'. | Must | Prototype | S4 |
| FR-RPL-02 | Replay screens shall show a banner 'Replay of YYYY-MM-DD'. | Must | Prototype | S4 |
| FR-RPL-03 | Every read request to the API shall accept an optional 'as_of' date. | Must | Planned | S4 |
| FR-RPL-04 | A results page shall show each model's scores (skill over persistence, CRPS, range accuracy, alert scores) by site, day ahead and test year, and mark the model in use. | Should | Prototype | S4 |
| FR-RPL-05 | Darya shall replay a whole monsoon and report floods caught, how many days ahead each was caught, false alarms and how often alerts switched on or off. | Should | Prototype | S4 |
| FR-RPL-06 | An automatic test shall replay a past date and fail if any input arrived after the forecast time. | Must | Prototype | S4 |

**UC-13: Replay a past day  (Researcher (also Flood Analyst); Must, Prototype; covers FR-RPL-01 to 03, 06)**

**Goal:** See exactly what Darya would have shown on a past day, using only the data that existed then. **Starts when:** Data exists for that day. The researcher picks it in replay mode. **Main flow:** 1. Darya sets 'now' to 08:00 PKT on the chosen day. 2. It hides every value which arrived after that time. 3. It shows the map, forecasts, flood chances and alerts the way they would have been. 4. A banner says 'Replay of YYYY-MM-DD'. **Alternative flows:** If the results for that day are not ready, Darya starts a replay run (UC-27) and shows the progress.

**UC-14: Compare models with simple baselines  (Researcher; Should, Prototype; covers FR-RPL-04, 05)**

**Goal:** See how well each model does compared with simple methods, by site, days ahead and year. **Alternative flows:** If a model has no result for a year, the cell says 'not evaluated'.

**UC-15: View data coverage  (Researcher; Should, Prototype; covers FR-MON-11)**

**Goal:** Know which sites and years each source covers before using it.

### 3.2.7 Feature F7: What-if scenarios

A digital twin should not only copy and forecast the river; it should also show how the river would respond to a change. Using this feature, a planner can make a change on a copy of the twin and see what happens at every site downstream. Two example questions are:

- If a dam upstream suddenly released an extra 200,000 cusecs for two days, when would it reach Taunsa and Guddu, how high would the peak be, and which flood levels would it cross?

- How much worse do our forecasts get if the gauge at Tarbela stops reporting?

**How it works.**  Darya starts from the state of the river on the chosen day and first simulates the coming days with no change. This is called the 'baseline'. It then applies the change at the chosen site and passes the water downstream one river stretch at a time, using the Muskingum routing method [16]. This method needs two settings for each stretch: roughly how long the water takes to travel down it, and how much the flood wave flattens on the way. We will tune these settings on FFC's daily flood-season flows for 2014 to 2023 (except 2019), which cover 19 sites. The flow from side streams joining between sites comes from GloFAS, corrected for its known systematic error. Where two rivers meet (for example Panjnad joining the Indus above Guddu), their flows are added together. The result of each site is compared with the baseline and with the FFD flood levels. The steps are shown in Figure 9.

**Rationale.**  Every scenario input is a value that Darya already stores. Muskingum routing is a standard method and it will be tuned on FFC barrage records (TBD-05). In our experiments, a routing model that was given the actual dam releases forecast as well as our best model. In a scenario, those releases are supplied by the planner. Results are labelled as hypothetical, kept apart from the live data and use neutral wording (C-10). **Priority: Must for the scenario engine and the two surge types (release and boundary inflow); Should or Could for the rest.**  The broken-gauge type already works as a prototype; the rest of it is planned.

![](media/srs_revised/image09.png)

Figure : Sequence diagram: creating and running a scenario (UC-16)

Table : Requirements: what-if scenarios (F7)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-SCN-01 | A planner shall create a scenario by choosing a start day (today or any past day with data), a type, its values, and 1 to 10 days to simulate. | Must | Planned | S8 |
| FR-SCN-02 | Release surge: the planner shall give a dam or barrage, the extra outflow (cfs), the start, how long it lasts (1 to 30 days) and its shape (flat, triangle or a day-by-day table). | Must | Planned | S8 |
| FR-SCN-03 | Boundary inflow surge (extra water entering at the top of the network): the planner shall give a boundary site and the extra inflow, either day by day or as a total volume (MAF) that Darya turns into daily flows. | Must | Planned | S8 |
| FR-SCN-04 | Release plan: the planner shall edit the daily outflow at Tarbela or Mangla. Darya shall check the reservoir stays within its operating range, if a table converting reservoir level to stored volume is available. | Should | Planned | S8 |
| FR-SCN-05 | Heavy rain: the planner shall add rain (mm per day, number of days) over the upper Indus. Darya shall turn it into Tarbela inflow using the HBV model [21]. | Could | Planned | S8 |
| FR-SCN-06 | Broken gauge: the planner shall hide chosen WAPDA gauges for chosen days and see the forecast with gaps filled by average values and by fill-first. | Should | Prototype | S4 |
| FR-SCN-07 | Darya shall pass the water downstream stretch by stretch using Muskingum routing tuned on FFC daily flows, add side inflows from GloFAS, and add flows together where rivers meet. | Must | Planned | S8 |
| FR-SCN-08 | For every downstream site, Darya shall report the peak flow, when the peak arrives, when the change first arrives (more than 5% above baseline), the highest flood level, and the difference from baseline. | Must | Planned | S8 |
| FR-SCN-09 | Scenario results shall be labelled 'hypothetical scenario, modelled', kept apart from live results, and never change live alerts. | Must | Planned | S8 |
| FR-SCN-10 | A saved scenario shall keep its inputs, a fingerprint of the base data and the model versions, and give the same result when run again. | Should | Planned | S6 |
| FR-SCN-11 | A planner shall be able to compare up to three scenarios side by side and export the comparison as CSV or PDF. | Should | Planned | S8 |
| FR-SCN-12 | Scenario screens, results and exports shall name places by site only, and never name a country or party. | Must | Planned | S8 |
| FR-SCN-13 | Darya shall refuse negative flows, durations outside 1 to 30 days and more than 10 days of simulation. It shall ask for confirmation when a peak is over three times the highest flow ever recorded at that site. | Must | Planned | S6 |
| FR-SCN-14 | Results shall show a range that reflects uncertainty in the routing settings. | Could | Planned | S4 |

**UC-16: Create and run a scenario  (Scenario Planner; Must, Planned; covers FR-SCN-01, 07 to 09, 12 to 14)**

**Goal:** Try a 'what if' change on a copy of the twin and see what happens downstream. **Starts when:** The planner has the Planner role and picks 'New scenario'. **Main flow:** 1. The planner picks a start day (today or any past day) and how many days to simulate (1 to 10). 2. The planner picks a scenario type (UC-17 to UC-21) and fills in its values. 3. Darya checks that the values are physically possible (for example, no negative flows). 4. Darya simulates the coming days from the state of the start day with no change. This is the 'baseline'. 5. It applies the change and passes the water down the river, stretch by stretch. 6. It compares the peak of each site with the FFD flood levels. 7. For every downstream site it shows: peak flow, when the peak arrives, when the change first arrives, the highest flood level reached, and the difference from the baseline. 8. Every result is labelled 'hypothetical scenario, modelled'. **Alternative flows:** Wrong values: Darya says which one is wrong and does not run. A river stretch has no tuned settings: Darya uses default travel times, widens the range and marks that stretch. The run takes more than 60 seconds: Darya stops it and reports a timeout.

**UC-17: Simulate a sudden release from a dam or barrage  (Scenario Planner; Must, Planned; covers FR-SCN-02)**

**Goal:** See how an extra release would travel downstream and which flood levels it would cross. **Starts when:** The planner picks the 'release surge' type in UC-16. **Main flow:** 1. The planner picks the dam or barrage (for example Tarbela or Mangla). 2. The planner enters the extra flow (cfs), start time, how long it lasts and its shape (flat, triangle or a day-by-day table). 3. Darya adds this to the normal outflow of the site and carries on with UC-16. **Alternative flows:** If the peak is more than three times the highest flow ever recorded there, Darya asks the planner to confirm it.

**UC-18: Simulate a sudden inflow at a boundary site  (Scenario Planner; Must, Planned; covers FR-SCN-03, 12)**

**Goal:** See the effect of a sudden rise in the water entering the network at its top end, for example a large release upstream. **Starts when:** The planner picks the 'boundary inflow surge' type in UC-16. **Main flow:** 1. The planner picks a boundary site (Tarbela, Warsak, Mangla, Marala, Balloki or Sulemanki). 2. The planner enters the extra inflow (peak cfs, start, length, shape), or a total volume (MAF) over a number of days. 3. Darya checks it and carries on with UC-16. **Alternative flows:** If a volume is given, Darya converts it into daily flows and shows the conversion.

**UC-19: Change a dam's release plan  (Scenario Planner; Should, Planned; covers FR-SCN-04)**

**Goal:** See what happens downstream if Tarbela or Mangla releases a different amount on each day. **Alternative flows:** If we do not have a level-to-storage table for the dam, the check is skipped and the result says so.

**UC-20: Simulate heavy rain over the upper Indus  (Scenario Planner; Could, Planned; covers FR-SCN-05)**

**Goal:** Estimate how extra rain over the upper Indus would change the flow into Tarbela and further down. **Alternative flows:** Other catchments are not supported yet; Darya says this.

**UC-21: Simulate a broken gauge  (Scenario Planner; Should, Prototype; covers FR-SCN-06; FR-FC-05)**

**Goal:** See how much the forecasts suffer when a gauge stops reporting, and how much fill-first helps.

**UC-22: Save and compare scenarios  (Scenario Planner; Should, Planned; covers FR-SCN-10, 11)**

**Goal:** Keep scenarios and compare up to three of them side by side. **Alternative flows:** If a saved scenario used an older model, Darya offers to rerun it and shows both.

### 3.2.8 Feature F8: Administration

Administrators keep Darya running: uploads, checking flagged data, flood levels, runs, models, users and system health. At present these jobs are done with command-line scripts. The admin pages are planned. **Priority: Must for flood levels, the run log and health checks; Should for the rest.**

Table : Requirements: administration (F8)

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| FR-ADM-01 | Administrators shall upload WAPDA workbooks through a page that uses the same reader as the command line and shows a summary before loading. | Should | Planned | S4 |
| FR-ADM-02 | Administrators shall review flagged records and add notes, without changing the original data. | Should | Planned | S7 |
| FR-ADM-03 | Administrators shall add new versions of a site's flood levels, with source and date. Levels must increase from Low to Exceptional. | Must | Planned | S5 |
| FR-ADM-04 | Administrators shall start live or replay runs and see how they are going. | Should | Planned | S4 |
| FR-ADM-05 | Administrators shall register new model versions with their files, settings, data fingerprint, code version and scores. A model can only be switched on if it passes the replacement test in NFR-SCI-02. | Should | Planned | S4 |
| FR-ADM-06 | Administrators shall add users and set their role (Viewer, Analyst, Researcher, Planner, Administrator). The last administrator cannot be removed. | Should | Planned | S6 |
| FR-ADM-07 | Darya shall log every run (ID, time, type, code version, data fingerprint, result, duration) and have a status page showing data freshness and how often the real flow fell inside the 80% range over the last 30 days. | Must | Planned | S4 |
| FR-ADM-08 | Every collector shall be runnable from the command line. | Must | Implemented | S6 |
| FR-AUD-01 | Every forecast, alert, watch and scenario result shall be traceable to its run, model version, inputs and flood-level version. | Must | Planned | S1 |

**UC-24: Upload a WAPDA sheet  (Administrator; Should, Implemented (command line); covers FR-ADM-01, 08; FR-ING-01, 15)**

**Goal:** Load a WAPDA workbook which was received by e-mail or on disk. **Alternative flows:** If the file is not a WAPDA report, Darya refuses it and says why. Dry run: Darya writes the summary file and loads nothing.

**UC-25: Review flagged data  (Administrator; Should, Planned; covers FR-ADM-02; FR-ING-10)**

**Goal:** Check the values that our cleaning rules flagged, without editing the original data.

**UC-27: Start a forecast run (live or replay)  (Administrator (or Scheduler); Should, Prototype; covers FR-ADM-04; FR-FC-01, 07, 08)**

**Goal:** Run the forecast and alert steps now, or for some past dates. **Alternative flows:** If a step fails, the run is marked as failed with the error. The previous results stay as the latest valid ones.

**UC-28: Register a new model version  (Administrator; Should, Planned; covers FR-ADM-05; FR-FC-09)**

**Goal:** Put a newly trained model into use only if it beats the current one (NFR-SCI-02). **Alternative flows:** If it fails, the model is stored but it cannot be switched on.

**UC-29: Manage users and roles  (Administrator; Should, Planned; covers FR-ADM-06; NFR-SEC-01)**

**Goal:** Control who is able to run scenarios and manage the system. **Alternative flows:** The last administrator can not be removed.

**UC-30: Check runs and system health  (Administrator; Must, Planned; covers FR-ADM-07; FR-ING-14)**

**Goal:** Spot failed collectors, late data or slow runs early on. **Starts when:** The administrator opens the status page. **Main flow:** 1. Darya shows how fresh each source is, the last runs with their status and time taken, the model versions in use, and how often the forecast ranges were right over the last 30 days. 2. Anything outside the normal limits is highlighted.

## 3.3 Performance Requirements

These targets assume the server which is described in Section 2.1.6 and the current amount of data.

Table : Performance requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| NFR-PER-01 | The daily forecast and alert run (not counting downloads) shall finish within 10 minutes. | Must | Planned | S4 |
| NFR-PER-02 | Forecasts shall be ready within 30 minutes of a WAPDA sheet being loaded. | Must | Planned | S4 |
| NFR-PER-03 | With 20 users at once, 95% of API requests shall be answered within 0.5 seconds. | Must | Planned | S6 |
| NFR-PER-04 | The map shall appear within 3 seconds on a 10 Mbit/s connection. Moving the day slider shall update the screen within 0.3 seconds for days already loaded. | Must | Prototype | S6 |
| NFR-PER-05 | A 10-day scenario for the whole network shall finish within 30 seconds. | Must | Planned | S8 |
| NFR-PER-06 | Replaying a whole monsoon (122 days) shall take no more than 30 minutes. | Should | Planned | S4 |
| NFR-PER-07 | Darya shall support at least 50 user accounts and 20 people using it at once. | Should | Planned | S6 |
| NFR-PER-08 | Ten years of data from all sources shall fit in 50 GB. | Should | Prototype | S6 |

## 3.4 Logical Database Requirements

All the data lives in one PostgreSQL database, with PostGIS for the map shapes. Each data source has its own table, because each one measures something different (ADR-019). Forecasts, alerts, scenarios and logs get their own tables as well. Figure 10 shows the main data and how it is connected.

![](media/srs_revised/image10.png)

Figure : Data model (UML class diagram)

Table : Database tables, built and planned

| Table | What it holds | Rows (Dec 2026) | Status |
|---|---|---|---|
| nodes | The 21 sites: name, river, location | 21 | Implemented |
| reaches | The 20 river stretches as map shapes | 20 | Implemented |
| daily_observations | WAPDA level, inflow, outflow and irrigation demand per site per day, with flags | 7,668 | Implemented |
| ffc_daily_flows | FFC flood-season daily flows, 19 sites, 9 seasons (2014-2023, except 2019) | 20,237 | Implemented |
| ffc_annual_peaks | Highest flow each year per site, 2010-2025 | 302 | Implemented |
| glofas_discharge | GloFAS daily flow per site, 2015-2026 | 91,182 | Implemented |
| imerg_rainfall | Satellite rain per site catchment, 2015-2026 | 91,266 | Implemented |
| rain_stations, pmd_rainfall | 120 PMD stations and their daily rain, 1981-2015 | 120; 651,552 | Implemented |
| rain_station_nodes | Which station's rain flows to which site | 623 | Implemented |
| sentinel1_scenes, sentinel1_reach_water | Satellite images used; water and flood area per stretch | 3,655; 4,245 | Implemented |
| thresholds | FFD flood levels per site, with versions | - | Planned |
| freshness, availability times | When each value arrived; latest date per source | - | Planned |
| forecast_runs, forecasts | Each run, and each forecast with its range and flood chances | - | Planned |
| alerts, alert_log, watches | Alert states, every change, and GloFAS watches | - | Planned |
| scenarios, scenario_results | Scenario inputs and results per site | - | Planned |
| model_versions, run_log | Registered models with scores; every run | - | Planned |
| users | E-mail, role and alert setting | - | Planned |

Table : Database requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| DB-01 | Every column holding a number shall include its unit in its name (for example inflow_cfs, level_ft, rain_mm, flood_km2). | Must | Implemented | S6 |
| DB-02 | Daily report values shall be stored as dates; exact times shall be stored in UTC. | Must | Implemented | S6 |
| DB-03 | Map shapes shall use PostGIS in standard latitude and longitude (WGS 84), with spatial indexes. | Must | Implemented | S6 |
| DB-04 | Source, site, date and variable together shall be unique, so a reload cannot create duplicates. | Must | Implemented | S6 |
| DB-05 | Twin states, forecasts, alert logs and scenario results shall only ever be added to, never edited. | Must | Planned | S2 |
| DB-06 | The database structure shall only change through versioned Alembic migration scripts (recorded, step-by-step schema changes). | Must | Implemented | S6 |
| DB-07 | Original data files shall never be deleted. A reload replaces a source's rows for that period, so every table can be rebuilt from the files. | Must | Implemented | S6 |
| DB-08 | The database shall be backed up daily, and restoring it shall be tested every month. | Should | Planned | S6 |

## 3.5 Design Constraints

### 3.5.1 Standards we follow

- **Flood levels:**  we use the levels published by PMD-FFD (Appendix C) and do not make up our own.

- **Units:**  we keep the units which the data owners use: cusecs for flow, feet for level, MAF for storage, mm for rain and km² for area. Any conversion (for example GloFAS m³/s to cusecs, multiplying by 35.3147) happens in one named function.

- **Time:**  ISO 8601, stored in UTC and shown in PKT.

- **Web:**  WCAG 2.1 level AA for accessibility [22], GeoJSON for the map data and OpenAPI 3 for the API.

- **Team process:**  every change goes through a pull request that is reviewed by another member, with Conventional Commit messages. Design decisions are recorded as ADRs.

### 3.5.2 Technology choices

Table : Technology choices and the options we considered

| Area | What we chose (ADR) | Other options | Why |
|---|---|---|---|
| Backend | Python + FastAPI (ADR-001), async database access (ADR-009) | Django, Flask | All of our data, satellite and ML work is in Python. FastAPI documents the API for us automatically. |
| Database | PostgreSQL + PostGIS (ADR-003, 026) | TimescaleDB, a separate GIS database | One place for both time series and map shapes, and it can answer map questions directly. |
| Dashboard | Next.js, MapLibre, Tailwind, TanStack Query, Recharts (ADR-002, 010 to 013) | Leaflet, Mapbox | Free mapping with no API key, and fast drawing. |
| Satellite | Google Earth Engine (ADR-027) | Copernicus Data Space, Planetary Computer | No need to download the images. The other options were out of date or harder to use. |
| Map and grid data | xarray, rasterio, GeoPandas (ADR-020) | Raw GDAL scripts | Standard, well-documented libraries. |
| Models | scikit-learn (ridge, kernel ridge); PyTorch only where needed | GNN, LSTM, LightGBM (boosted decision trees) | In our experiments the simpler models won. |
| Hosting | Supabase (hosted PostgreSQL) for development (ADR-007); Docker Compose on one Linux server (planned) | Paid cloud services | Free, and starts with one command. |

### 3.5.3 Data limits

- PMD rainfall stops in 2015, and there is no live feed from PMD.

- Satellite passes are irregular (usually every 4 days, but sometimes 10 to 24 days apart). Flooded rice fields in Punjab can look like flood water.

- GloFAS misses the flood peaks below dams (for example, it showed only about half of Mangla's 2022 peak). We use it for history and side inflows, and not as a substitute for measured flow.

## 3.6 Software System Attributes

### 3.6.1 Reliability and availability

Table : Reliability and availability requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| NFR-REL-01 | If one collector fails, the others and the forecast run shall still go ahead. The missing inputs shall be marked late. | Must | Planned | S4 |
| NFR-REL-02 | Loading the same files again shall give exactly the same tables (same row counts and checksums). | Must | Implemented | S6 |
| NFR-REL-03 | If a forecast run fails, the previous results shall stay in place and the run shall be marked as failed. | Must | Planned | S6 |
| NFR-REL-04 | We shall lose at most 24 hours of data in a failure, and be back up within 8 hours. | Should | Planned | S6 |
| NFR-AVL-01 | The dashboard and API shall be up at least 95% of the time from June to October, and 90% in other months. | Should | Planned | S1 |
| NFR-AVL-02 | Maintenance during the monsoon shall not happen between 06:00 and 12:00 PKT. | Should | Planned | S4 |

### 3.6.2 Security

Table : Security requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| NFR-SEC-01 | Scenarios, alert settings and admin pages shall require a login with the right role. The server shall check the role on every request. | Must | Planned | S6 |
| NFR-SEC-02 | Passwords and keys (database, APIs, Earth Engine) shall only be kept in environment variables or .env files, which are never committed to git. | Must | Implemented | S6 |
| NFR-SEC-03 | Any shared deployment shall use HTTPS. | Must | Planned | S6 |
| NFR-SEC-04 | Uploads shall only accept .xls or .xlsx files up to 20 MB, and macros shall never run. | Must | Planned | S6 |
| NFR-SEC-05 | If we store passwords, they shall be hashed with bcrypt or Argon2. | Must | Planned | S6 |
| NFR-SEC-06 | Read requests shall be limited to 60 per minute per user. | Should | Planned | S6 |
| NFR-SEC-07 | Libraries shall be checked for known security problems before each release. | Should | Planned | S6 |
| NFR-SEC-08 | Backend code shall only talk to the database through the ORM (a library that builds safe queries), never with hand-built SQL strings. | Must | Prototype | S6 |

### 3.6.3 Maintainability and portability

Table : Maintainability and portability requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| NFR-MNT-01 | Data collection, the twin, forecasting, risk, scenarios and the API shall be separate modules. The dashboard shall only talk to the API. | Must | Prototype | S6 |
| NFR-MNT-02 | Adding a data source shall only need a new collector, table, migration and ADR. | Must | Implemented | S6 |
| NFR-MNT-03 | Backend tests shall follow the app's folder layout and cover at least 70% of backend code. All tests must pass before merging. | Should | Prototype | S6 |
| NFR-MNT-04 | Every change shall go through a reviewed pull request. | Must | Implemented | S6 |
| NFR-MNT-05 | Every technical decision shall be recorded as an ADR. | Must | Implemented | S6 |
| NFR-POR-01 | The whole system shall start on a Linux server with one Docker Compose command. | Should | Planned | S6 |
| NFR-POR-02 | Development shall work on Windows, macOS and Linux (Python 3.13+, Node.js 22+). | Must | Implemented | S6 |
| NFR-POR-03 | The dashboard shall work in the last two versions of Chrome, Edge, Firefox and Safari. | Must | Prototype | S6 |

### 3.6.4 Usability, accessibility and privacy

Table : Usability, accessibility and privacy requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| NFR-USE-01 | Colours shall meet WCAG 2.1 AA contrast. Flood levels shall never be shown by colour alone. | Must | Prototype | S6 |
| NFR-USE-02 | Every number shall show its unit and date. Every modelled or hypothetical value shall say so. | Must | Prototype | S1 |
| NFR-USE-03 | In a test with at least 5 first-time users, at least 4 shall find tomorrow's forecast for a site within 2 minutes, without help. | Should | Planned | S1 |
| NFR-USE-04 | A first-time planner shall be able to set up and run a release scenario within 5 minutes using only the on-screen help. | Should | Planned | S8 |
| NFR-USE-05 | Numbers shall use thousand separators and familiar units (cusecs, ft, km², mm). | Must | Prototype | S6 |
| NFR-PRV-01 | Darya shall store no personal data except each user's e-mail, role and settings, and shall not track users. | Must | Planned | S6 |
| NFR-PRV-02 | The dashboard shall set no advertising or analytics cookies. | Must | Prototype | S6 |

### 3.6.5 Scientific quality

People may judge the flood risk from what Darya shows, so the quality of its forecasts is a requirement as well. Our experiment results set the bar.

Table : Scientific quality requirements

| ID | Requirement | Priority | Status | Source |
|---|---|---|---|---|
| NFR-SCI-01 | No forecast, replay or test shall use data that arrived after its forecast time. Our 28 leakage tests (checks that no later data is used) shall pass. | Must | Prototype | S4 |
| NFR-SCI-02 | A new model shall only replace the current one if, trained on past years and tested on later ones, it does better by at least 0.03 in skill over persistence (0.05 for 7 days ahead) in both test years, with the gain clearly above zero. | Must | Prototype | S4 |
| NFR-SCI-03 | Overall forecast error (CRPS) shall be at most 95% of that of a 'tomorrow equals today' forecast with a range, on the 2025 and 2026 monsoons. | Must | Prototype | S4 |
| NFR-SCI-04 | The 80% range shall contain the real value on 70% to 90% of monsoon days. Accuracy on flood days shall be shown to users. | Must | Prototype | S4 |
| NFR-SCI-05 | In replay, alerts shall catch at least 80% of Low-level floods at least 1 day ahead, about 2 days ahead on average, with at most 20% false alarms. | Must | Prototype | S4 |
| NFR-SCI-06 | Before scenarios lose their 'experimental' label, routed flows shall match FFC records that were not used for tuning, with a score of at least 0.6 (NSE) at each main-river site from Chashma to Kotri. | Must | Planned | S8 |
| NFR-SCI-07 | Satellite flood maps shall be checked against another product (for example Copernicus Global Flood Monitoring, GFM) before being used for more than a rough map layer. | Should | Planned | S3 |
| NFR-SCI-08 | Experiments shall write down their pass mark before running, and use a fixed dataset. | Must | Implemented | S4 |

## 3.7 Legal, Ethical and Social Requirements

These are the legal, ethical and social issues which matter for Darya. For each one, the table says what we do about it and how we check it.

Table : Legal, ethical and social requirements and how we check them

| ID | Issue | What we do | How we check |
|---|---|---|---|
| LEG-01 | People must not mistake Darya for an official warning. | A fixed disclaimer bar; 'modelled' and 'hypothetical' labels; links to PMD-FFD and NDMA; no public alerts. | Check every screen against a checklist. An automatic test checks that every alert has the disclaimer. |
| LEG-02 | We must follow data licences and sharing permissions. | Licence terms are in Table 4. Credits on the map and on the sources page. We never publish the raw WAPDA or PMD files. | Licence review before each release. Check that data folders are excluded from git. |
| LEG-03 | Scenarios about water from upstream are sensitive. | Neutral wording, by site only. No country or party is named. Results are labelled hypothetical. Only signed-in planners can run them. | Review scenario screens and exports against C-10. Supervisor sign-off. |
| ETH-01 | Users should not trust forecasts more than they deserve. | Ranges, chances, 'not tested' for High and above, a note about flood days, and the freshness badge. | Measure range accuracy in replay (NFR-SCI-03 to 05). |
| ETH-02 | Places without gauges must not look safe. | 'Not assessed' style, modelled watches, and a coverage page showing gaps. | Check that every site without a gauge shows its data status. |
| ETH-03 | Every alert should be checkable later. | Alert log with inputs, model version and fingerprints; replay. | Replaying a logged alert gives the same result. |
| SOC-01 | Darya should work for different kinds of users. | WCAG 2.1 AA, shapes and text as well as colour, plain labels. | Automatic contrast check and a keyboard-only test. |
| SOC-02 | Running costs and energy use should stay low. | Daily batch runs on one small server. Satellite data is processed in the cloud, with no downloads. | Measured run times (NFR-PER-01) and monthly hosting cost. |
| SOC-03 | User privacy. | We keep only minimal account data and do no tracking. | Review the database and the dashboard's network requests. |

Checked so far: the data folders and .env files are excluded from git (LEG-02).

# 4. Verification

This section sets out the test methods, the main test cases with their results so far, and how the requirements link to use cases, components and tests.

## 4.1 How we will test

Table : Test methods

| Method | Used for | Example |
|---|---|---|
| Automated test | Requirements with clear inputs and outputs | WAPDA reader tests on real sheets; alert on/off unit tests |
| Demonstration | Screens and end-to-end flows | Replaying the 2022 flood in the dashboard |
| Analysis | Forecast quality and speed | Scores from replay; load test results |
| Inspection | Labels, wording, licences and code structure | Disclaimer checklist; ADR review |

- **Unit tests**  (pytest for the backend, Vitest for the dashboard): data readers, cleaning rules, unit conversion, the alert on/off rule, and one routing step.

- **Integration tests:**  collector to database, API to database, and the leakage tests.

- **System tests:**  the full daily run and replay, scenario runs, and the dashboard working together with the API.

- **Acceptance tests:**  the success criteria in Section 1.2.4 and Section 3.6.5, along with usability tests with first-time users.

**Where we are now:** the repository has around 300 automated backend tests (readers, cleaning rules and loaders for every source built so far) and 10 dashboard tests. On 16 December 2026 we re-ran the 227 backend unit tests which need no database, and all of them passed. Our experiment branches hold the 28 leakage tests and the scoring code behind the numbers in this document. The last column of Table 32 records which test cases have been run. Defects are logged as GitHub issues and fixed through pull requests, for example an error in the order of the FFC database migrations (commit 44f1c86) and FFC values that were copied wrongly (issue #13, still open).

## 4.2 Main test cases

Table : Main test cases and pass criteria

| Test | Checks | What we do | It passes if | Result so far |
|---|---|---|---|---|
| TC-01 | FR-ING-01, 10 | Read all WAPDA workbooks, including ones with Summary sheets and known typos | Only daily sheets are read. Every known typo is flagged. Nothing is silently dropped. | Passed: WAPDA reader unit tests (16 Dec 2026) |
| TC-02 | FR-ING-11, NFR-REL-02 | Load each source twice | Same row counts and checksums, no duplicates. | Passed in the real loads: no duplicates |
| TC-03 | FR-ING-09, DB-01 | Check every table | Every row has a source, date and load time. Every number column name ends in a unit. | Not run yet |
| TC-04 | FR-TWN-05, FR-RPL-06, NFR-SCI-01 | Replay 15 Aug 2025 and list all inputs | No input arrived after 08:00 PKT that day. All 28 leakage tests pass. | Met in experiment code (28 leakage tests); system test in R2 |
| TC-05 | FR-FC-03, NFR-SCI-02 | Replay the 2025 and 2026 monsoons | Kernel ridge beats ridge at Chashma (1 day ahead) by at least 0.03 in skill over persistence in both years. | Met in experiments: skill over persistence was 0.14 to 0.36 higher than ridge in each of four years; system test in R2 |
| TC-06 | FR-FC-05 | Hide Tarbela's gauge for 5 days and run | The gaps are filled and flagged, 'gauge estimated' appears, and the forecast for Chashma still beats 'tomorrow equals today'. | Met in experiments [4]; system test in R2 |
| TC-07 | FR-RSK-01, NFR-SCI-03, 04 | Replay 2025 and 2026 | CRPS at most 95% of that of a 'tomorrow equals today' forecast. The 80% range is right on 70% to 90% of days. | Met in experiments: CRPS about 90% of the baseline's; real flow inside the range on 74% to 79% of days |
| TC-08 | FR-ALR-01, 02 | Unit-test the alert rule | Stays off below p, turns on above p, stays on between p/2 and p, and turns off at p/2 or below. Medium is never on without Low. | Not run yet (R2) |
| TC-09 | NFR-SCI-05, FR-RPL-05 | Replay alerts for 2022 to 2026 | At least 80% of Low floods are caught at least 1 day ahead, about 2 days ahead on average, with at most 20% false alarms. | Met in experiments: 85% caught, 2.4 days ahead, 15% false alarms |
| TC-10 | FR-ALR-04, FR-AUD-01 | Force an alert change in replay | One log entry with every required field. Replaying it gives the same result. | Not run yet |
| TC-11 | FR-SCN-02, 08 | Release an extra 200,000 cfs from Tarbela for 2 days | Peak, arrival time and flood level are shown for every downstream site, reaching the sites in upstream-to-downstream order. | Not run yet (R4) |
| TC-12 | FR-SCN-07, NFR-SCI-06 | Run the routing on FFC seasons not used for tuning, from Chashma to Kotri | NSE of at least 0.6 at each main-river site. | Not run yet (R4) |
| TC-13 | FR-SCN-09, 12 | Check scenario results and exports | Labelled hypothetical. No country or party named. Live alerts unchanged. | Not run yet (R4) |
| TC-14 | FR-SCN-13 | Enter a negative flow, a 40-day surge and a 15-day run | Each one is refused with a clear message, and nothing runs. | Not run yet (R4) |
| TC-15 | FR-MON-01 to 04, 12 | Open the dashboard on replay data | All sites and stretches show. Panel values have units and dates. The disclaimer is visible. | Partly: checked on sample data |
| TC-16 | NFR-PER-03, 04 | Load test with 20 users; time the map loading | 95% of requests within 0.5 s. The map appears within 3 s. | Not run yet |
| TC-17 | NFR-PER-05 | Time ten full-network scenarios | Each finishes within 30 s. | Not run yet (R4) |
| TC-18 | NFR-SEC-01, 04 | Call admin and scenario requests without logging in; upload a .exe file and a 50 MB file | Requests are refused (HTTP 401 or 403). Both uploads are rejected. | Not run yet (R5) |
| TC-19 | NFR-USE-01, SOC-01 | Run a contrast checker; use the dashboard with only a keyboard | No contrast failures. Every control can be reached. | Not run yet |
| TC-20 | NFR-USE-03 | Usability test with 5 first-time users | At least 4 of 5 find tomorrow's forecast within 2 minutes. | Not run yet (R5) |

## 4.3 Traceability

This table links each group of requirements to its use cases, the part of the code which will deliver it, and the tests that check it. Along with the Source column in each requirements table, it lets us follow any requirement from where it came from all the way to its test.

Table : Traceability matrix

| Requirements | Use cases | Part of the system | Tests |
|---|---|---|---|
| FR-ING-01 to 17 | UC-23 to 25 | Data collectors (ingest), scripts | TC-01 to 03 |
| FR-TWN-01 to 07, DB-01 to 08 | UC-01 to 03, UC-26 | Twin, database models, migrations | TC-03, TC-04 |
| FR-MON-01 to 12, UI-01 to 09 | UC-01 to 06 | Dashboard: map, panels, slider | TC-15, TC-19 |
| FR-FC-01 to 10 | UC-07, 27, 28 | Forecasting: input builder, gap filler, models | TC-04 to 06 |
| FR-RSK-01 to 06 | UC-07, 08 | Risk: ranges and flood chances | TC-07 |
| FR-ALR-01 to 10 | UC-09 to 12 | Risk: alerts and watches | TC-08 to 10 |
| FR-RPL-01 to 06 | UC-13 to 15 | Replay, API 'as of', results page | TC-04, TC-09 |
| FR-SCN-01 to 14 | UC-16 to 22 | Scenario engine, routing, scenario workspace | TC-11 to 14, TC-17 |
| FR-ADM-01 to 08, FR-AUD-01 | UC-24 to 30 | Admin API, run log, status page | TC-10, TC-18 |
| NFR-PER-01 to 08 | All | All | TC-16, TC-17 |
| NFR-SEC, NFR-PRV | UC-16, UC-24 to 29 | API logins, uploads | TC-18 |
| NFR-SCI-01 to 08 | UC-07 to 14, UC-16 | Forecasting, risk, scenarios | TC-04, 05, 07, 09, 12 |
| NFR-USE, LEG, ETH, SOC | All user-facing | Dashboard | TC-13, 15, 19, 20 |
| NFR-REL, NFR-AVL, NFR-MNT, NFR-POR, COM | All | Collectors, run log, deployment | TC-02; others planned |

Every requirement group in Table 33 has at least one test case. Till now, 8 of the 20 test cases have been run, fully or partly (Table 32).

# Appendix A: Open Issues

Table : Open issues still to be decided

| ID | Issue | Owner | Needed by |
|---|---|---|---|
| TBD-01 | Confirm when the daily sheet of WAPDA is really published (we assume 08:00 PKT the next day). | Data | R2 |
| TBD-02 | Choose a job scheduler (built into the backend, or cron) and record an ADR. | Backend | R2 |
| TBD-03 | Choose how the users log in (our own accounts or an outside provider) and record an ADR for it. | Backend | R5 |
| TBD-04 | Get level-to-storage tables for Tarbela and Mangla for the release-plan check (FR-SCN-04). | Data | R4 |
| TBD-05 | Tune and test the routing settings for each stretch on FFC data, and decide how canal withdrawals at barrages will be handled. | Models | R4 |
| TBD-06 | Fix the differences in the flood levels at Panjnad, Warsak and Nowshera between FFD's website and our copy. | Data | R2 |
| TBD-07 | Send the formal request for gauge records to FFD/WAPDA through our supervisor. | Team | Jan 2027 |
| TBD-08 | Load the FFC daily flows for 2012 and 2013 (report pages that lack dates) and 2019 (scanned report). | Data | R4 |
| TBD-09 | Check PMD station locations against an official list. | Data | R5 |
| TBD-10 | Decide where to host the final demo. | Team | R5 |
| TBD-11 | Decide whether to replace GloFAS at never-measured sites with the model trained on the 19 FFC sites (Table 15). | Models | R4 |
| TBD-12 | Re-check kernel ridge for Tarbela outflow, since its gain over ridge was not confirmed on the FFC flood seasons. | Models | R2 |

# Appendix B: River Sites

Table : The 21 sites (locations accurate to about 0.05°)

| Site | River | Type | Lat (°N) | Lon (°E) | Measured by WAPDA |
|---|---|---|---|---|---|
| Tarbela | Indus | Dam | 34.09 | 72.69 | Yes |
| Ghazi Barotha | Indus | Barrage | 33.98 | 72.65 | Yes |
| Jinnah (Kalabagh) | Indus | Barrage | 32.92 | 71.52 | Yes |
| Chashma | Indus | Barrage | 32.43 | 71.38 | Yes |
| Taunsa | Indus | Barrage | 30.51 | 70.85 | No |
| Guddu | Indus | Barrage | 28.42 | 69.71 | No |
| Sukkur | Indus | Barrage | 27.68 | 68.85 | No |
| Kotri | Indus | Barrage | 25.44 | 68.32 | No |
| Warsak | Kabul | Dam | 34.17 | 71.36 | Yes |
| Nowshera | Kabul | Gauge | 34.01 | 71.98 | No |
| Mangla | Jhelum | Dam | 33.14 | 73.64 | Yes |
| Rasul | Jhelum | Barrage | 32.68 | 73.52 | No |
| Marala | Chenab | Headworks | 32.67 | 74.46 | No |
| Khanki | Chenab | Headworks | 32.41 | 73.97 | No |
| Qadirabad | Chenab | Barrage | 32.32 | 73.69 | No |
| Trimmu | Chenab | Barrage | 31.14 | 72.15 | No |
| Balloki | Ravi | Headworks | 31.22 | 73.86 | No |
| Sidhnai | Ravi | Barrage | ~30.6 | ~72.1 | No |
| Sulemanki | Sutlej | Headworks | 30.38 | 73.87 | No |
| Islam | Sutlej | Headworks | 29.83 | 72.55 | No |
| Panjnad | Panjnad | Headworks | 29.35 | 71.02 | No |

How the sites are connected, upstream to downstream. Indus: Tarbela → Ghazi Barotha → Jinnah → Chashma → Taunsa → Guddu → Sukkur → Kotri. Kabul: Warsak → Nowshera → Jinnah. Jhelum: Mangla → Rasul → Trimmu. Chenab: Marala → Khanki → Qadirabad → Trimmu → Panjnad. Ravi: Balloki → Sidhnai → Panjnad. Sutlej: Sulemanki → Islam → Panjnad. Then Panjnad → Guddu.

# Appendix C: PMD-FFD Flood Levels

Table : Flood levels in thousands of cusecs (PMD-FFD, taken in Oct 2026)

| Sites | Low | Medium | High | Very High | Exceptional |
|---|---|---|---|---|---|
| Tarbela, Attock, Kalabagh (Jinnah), Chashma, Taunsa | 250 | 375 | 500 | 650 | 800 |
| Guddu, Sukkur | 200 | 350 | 500 | 700 | 900 |
| Kotri | 200 | 300 | 450 | 650 | 800 |
| Warsak | 40 | 60 | 100 | 150 | - |
| Nowshera | 60 | 90 | 140 | 200 | - |
| Mangla, Rasul | 75 | 110 | 150 | 225 | 300 |
| Marala, Khanki, Qadirabad | 100 | 150 | 200 | 400 | 600 |
| Trimmu | 150 | 200 | 300 | 450 | 600 |
| Panjnad | 150 | 250 | 400 | 550 | 700 |
| Jassar (Ravi) | 50 | 75 | 100 | 150 | 200 |
| Shahdara, Balloki | 40 | 65 | 90 | 135 | 180 |
| Sidhnai | 30 | 46 | 60 | 90 | 130 |
| Sulemanki, Islam | 50 | 80 | 120 | 175 | 225 |

Attock, Jassar and Shahdara are listed the way FFD publishes them; they are not Darya sites. These levels have to be checked against FFD's live website before they are used (TBD-06).

# Appendix D: Where the Requirements Came From

Table : Sources of requirements (the S-codes in the requirement tables)

| Code | Source | Date | Main requirements it led to |
|---|---|---|---|
| S1 | Our supervisor's reviews | Dec 2026 | Disclaimers and neutral wording, traceable alerts |
| S2 | The approved project proposal [23] | 2026 | Core monitoring, forecasting and dashboard |
| S3 | Our review of the data sources | 10 Nov 2026 | Careful use of GloFAS, Sentinel-1 for mapping, the need for FFC data, and showing the data coverage |
| S4 | Our experiment results | 6 to 14 Dec 2026 | Which model goes where, fill-first, ranges, the alert rule, watches, replay, the quality targets |
| S5 | PMD-FFD's published flood levels | Oct 2026 | The flood level scale and limits |
| S6 | Our own design decisions (ADR-001 to ADR-052) | Oct to Dec 2026 | Tech stack, data rules, units, team process |
| S7 | Data owners' formats and permissions (WAPDA, PMD) | Oct to Nov 2026 | How we read their files, flags, no sharing of raw data |
| S8 | The digital-twin concept: a twin is updated from real data and it is used to understand, predict and test changes [12] | Oct to Dec 2026 | What-if scenarios (F7) and their quality targets |

# Appendix E: Minimum Viable System and Technical Feasibility

The minimum viable system (MVS) covers the core use case of Darya: what the river is doing now and what it will probably do next, with an uncertainty range, from real data. Table 38 shows what runs today and how each part was checked, and Table 39 shows how the design meets the main quality requirements.

Table : What the MVS runs today

| Part | What runs today | How we checked it | Status |
|---|---|---|---|
| Data collection (F1) | Seven sources loaded from the real files into PostgreSQL and PostGIS (Table 22); PMD-FFD flood levels are kept as a file copy until their table gets built (R2). | Reader, cleaning and loader tests; reloads create no duplicates. | Implemented |
| River network (F2) | 21 sites and 20 river stretches stored as a directed graph with map shapes. | Checked against HydroRIVERS. | Implemented; versioned state planned |
| Forecasts, ranges and alerts (F4, F5) | Ridge, kernel ridge, fill-first, adaptive ranges and the on/off alert rule, replayed day by day over the 2025 and 2026 monsoons in our experiment code. | Pass marks set before each run, training on past years only, 28 leakage tests. | Prototype |
| Dashboard (F3) | Map, river diagram, day slider, site and stretch panels, results and data pages. | Runs on sample data; 10 dashboard tests. | Prototype |
| API (Section 3.1.3) | Endpoints designed (Table 10); the dashboard already expects them. | Not yet. | Planned (R2, R3) |

Table : How the design meets the main quality requirements

| Requirement | Design mechanism |
|---|---|
| NFR-SCI-01: no future data | Every value stores when it became available (available_at), and every read takes an 'as of' time (FR-ING-12, FR-RPL-03). |
| NFR-REL-02: reloads give the same tables | A unique key on source, site, date and variable (DB-04). |
| NFR-REL-03: a failed run keeps old results | Runs and results are only ever added; a run is marked as complete only after its last step (DB-05, UC-27). |
| NFR-PER-04: fast map and slider | The dashboard reads precomputed daily results and reuses days it has already loaded. |
| NFR-MNT-01: separate modules | Collectors, twin, forecasting, risk, scenarios and the API are separate backend modules; the dashboard only talks to the API. |
| NFR-USE-01: not colour alone | Site markers use shape and text as well as colour (UI-03). |

**Riskiest technical component.** The biggest risk was whether any model could forecast reliably from so little measured data (6 sites, from July 2022), so we tested this first. In a day-by-day replay of 2025 and 2026 with no future data, the full forecasting chain (gap filling, models and ranges) had about 10% lower CRPS than a 'tomorrow equals today' forecast with a calibrated range, in both of the years. The other risks are listed in Table 40.

Table : Remaining technical risks and fallbacks

| Risk | Fallback | Tested? |
|---|---|---|
| A WAPDA gauge stops reporting | Fill-first estimate, tagged 'gauge estimated' | Yes: with the gauge at Tarbela missing, Chashma keeps a skill over persistence of 0.30 to 0.42 |
| Dam releases cannot be predicted | At Mangla, assume the last measured release continues | Yes: no model beat it in 2025 |
| The WAPDA sheet arrives late | Forecast again when it arrives; show 'inputs late' | Cost of a late sheet measured; the re-run is not built yet |
| Ranges too narrow on flood days | Show users the flood-day accuracy and warn them | Measured: on flood days, only 55% to 62% of the real flows fall inside the 80% range |
| Scenario routing not accurate enough | Label scenarios experimental until NFR-SCI-06 passes; use default travel times and a wider range | Not yet |
| Long gauge records are not available | Use FFC flood-season records (19 sites, 2014 to 2023 except 2019) | Yes: loaded and used in our tests |

# Appendix F: Project Progress and Team Contributions

We track our work in GitHub issues and pull requests, a dated progress log (docs/PROGRESS.md) and decision records (ADR-001 to ADR-052). Table 41 compares the plan in the proposal with what has been done.

Table : Planned and completed work

| Milestone | Planned | Where it stands (16 Dec 2026) |
|---|---|---|
| M1 Research and design | Oct to Nov 2026 | Done: literature review, data sources confirmed, design and 52 ADRs. The gauge-record request still has to be sent (TBD-07). |
| M2 Data and satellite pipeline | Dec 2026 to Jan 2027 | Mostly done early: seven sources loaded, and satellite water area for every river stretch. Still to do: scheduling, and recording when each value arrived (R2). |
| M3 Forecasting models | Feb to Mar 2027 | Brought forward to Dec 2026: our experiments chose the models. The planned GNN was dropped (CH-02). |
| M4 Dashboard and integration | Apr to May 2027 | Dashboard built and running on sample data. The API and its connection are planned (R2, R3). |
| M5 Testing and final demo | Jun 2027 | Not started. The test plan is in Section 4. |

**How the plan changed.** Data loading was finished early, so forecasting was moved forward. The time saved by dropping the GNN went into replay, alerts and scenarios. FFC records were added since long gauge records are not available yet (CH-06).

Table : Who did what

| Member | Planned responsibilities | Delivered so far (evidence) |
|---|---|---|
| M. Ali Mubashir | Data collection pipeline, baseline models, Python backend | Forecasting experiments (six rounds [4]), estimating rain and flow at ungauged sites, and checks against FFC records (experiment branches) |
| Rohail Najmi | Satellite water detection, GNN model, Next.js dashboard | Dashboard, PMD rainfall, older WAPDA sheets (back-fill), PMD station links, FFC daily flows (pull requests #1, #5, #6, #10 to #12; issues #2, #3, #7) |
| Hasaan Hameed | Database and cleaning, testing and evaluation, alerts and risk view | WAPDA reader and load, GloFAS, IMERG and Sentinel-1 collectors, FFC annual peaks, and the data-source review (progress log, issue #8) |
