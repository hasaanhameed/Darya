<!-- Converted from context_for_team.docx. The original .docx is in ../docx/. -->

**DARYA**

Project context: everything we have done so far

A plain-language handover for the team  |  as of 16 December 2026

Read this first if you are new to the project or have been away. It explains what Darya is, what data we have, every experiment we ran and what it showed, where everything lives, what we assumed, and what is still open.

Darya is a research prototype and decision-support tool. It is not an official flood-warning service; official warnings come from PMD-FFD and the Federal Flood Commission.

# Contents

# 1. The one-page version

Darya is our final-year project: a digital twin of the Indus river system for flood monitoring and short-range forecasting. It joins river, rainfall and satellite data into one database, forecasts river flow 1 to 3 days ahead with an uncertainty range, and shows explained flood risk on a web map. It is a support tool, not an official warning service.

**Where we are (16 December 2026):**

- **Data is done early.**  Six sources are loaded (about 870,000 rows), plus FFC daily flows for 19 of our 21 nodes over 9 flood seasons. That took us from 6 measured sites to 19.

- **Experiments are done.**  About 30 pre-registered experiments. The honest headline: a simple ridge regression on upstream gauges is very hard to beat. Almost every fancy method failed its pre-set bar.

- **The best result so far:**  on the FFC data, graph ridge beats 'tomorrow = today' at 13 of 19 nodes at lead 1 and 16 of 19 at lead 3, with the largest gains on the lower Indus (Guddu and Sukkur keep +0.4 to +0.7 out to lead 5).

- **The dashboard works on sample data.**  The API, twin, risk and alert modules are designed but not built yet (milestone M4, April to May 2027).

- **A paper draft exists**  (docs/PAPER_DRAFT.md) built around these honest results.

- **Tonight's plan:**  a GNN travel-time bet (Section 9). No results yet.

| Number | What it means |
|---|---|
| 21 nodes, 20 reaches | Dams, barrages and gauges on six rivers, joined upstream to downstream |
| 19 of 21 | Nodes with measured daily flood-season flow (FFC 2014-2018, 2020-2023) |
| ~870,000 rows | Loaded across WAPDA, FFC, PMD, GloFAS, IMERG and Sentinel-1 |
| ~30 experiments | Each with a pass bar written and committed before it ran |
| 388 + 9 tests | Backend and frontend automated tests passing |
| 4 of 8 | FFC benchmark bets that passed (graph inputs, barrages, GloFAS input; one more missed by one) |

# 2. Team and roles

| Person | Main area | Second area | Third area |
|---|---|---|---|
| M. Ali Mubashir | Data collection pipeline | Baseline models | Python backend |
| Rohail Najmi | Satellite water detection | GNN model | Next.js dashboard |
| Hasaan Hameed | Database and cleaning | Testing and evaluation | Alerts and risk view |

Every change goes on a branch off main and is reviewed by another member before it is merged.

# 3. How Darya works, in plain words

Think of Darya as six steps that run every day:

| Step | What happens | Built? |
|---|---|---|
| 1. Ingest | Download each source, keep the raw file untouched, parse it, flag odd values, load it | Yes |
| 2. Satellite water | Measure water and flood area per river reach from Sentinel-1 radar | Yes |
| 3. Update the twin | Write a new version of every reach's state (history is never overwritten) | Designed |
| 4. Forecast | At 08:00 PKT, forecast flow for the next 3 unreported days with an 80% range | Research code |
| 5. Risk and alerts | Turn forecasts into FFC flood categories with reasons; raise alerts | Designed |
| 6. Serve and show | REST API and the Next.js map dashboard | Dashboard on sample data |

![](media/context_for_team/image01.png)

Figure 1. The layered architecture

**Stack:**  FastAPI (Python) backend, PostgreSQL with PostGIS, pandas / xarray / GeoPandas for data, scikit-learn and PyTorch for models, Next.js with MapLibre, Tailwind 4, TanStack Query and Recharts for the dashboard. Every decision is recorded as an ADR in docs/DECISIONS.md (ADR-001 to ADR-052).

**One thing to understand about timing.**  A forecast issued on day T at 08:00 PKT can only use data reported by then. WAPDA and FFC report day d on the morning of d+1. So 'lead 1' is day T itself (it is not reported until tomorrow), lead 2 is T+1 and lead 3 is T+2. 'Persistence' means 'the last reported value', which is day T-1.

# 4. The data we have

| Source | Provides | Unit | Coverage | Rows |
|---|---|---|---|---|
| WAPDA Hydel Synopsis | Dam level, inflow, outflow | ft, cfs | 6 sites, Jul 2022 to Oct 2026 | 7,668 |
| FFC annual reports (daily) | Inflow, outflow, level | cfs, ft | 19 nodes, Jul to Oct 2014-18 and 2020-23 | 20,237 |
| FFC peak tables | Yearly peak flow and date | cfs | 19 nodes, 2010 to 2025 | 302 |
| PMD rainfall | Daily gauge rain | mm | 120 stations, 1981 to 2015 | 651,552 |
| GloFAS v4.0 | Modelled discharge | m3/s | 21 nodes, 2015 to Nov 2026 | 91,182 |
| GPM IMERG Late V07 | Catchment and local rain | mm | 21 nodes, 2015 to Nov 2026 | 91,266 |
| Sentinel-1 SAR | Water and flood area per reach | km2 | 20 reaches, Jun to Oct 2022-26 | 4,245 |

## 4.1 Data quirks everyone must know

- **WAPDA:**  only trust the per-day sheets. The 'Summary' and 'Monthly' sheets are wrong in places. A '-' means missing, never zero. Total outflow is the trusted figure. Ghazi Barotha's flow is the power channel, not the river, so it is never scored.

- **FFC dates are one day later than WAPDA's**  at Tarbela, Chashma and Mangla (FFC repeats WAPDA's previous-day inflow). Shift before joining.

- **FFC coverage:**  2014-2017 have 18 nodes (no Khanki); 2018 ends on 15 October; 2012 and 2013 have no dates and 2019 is scanned, so those three seasons are not loaded yet.

- **Do not use Panjnad outflow for July 2022:**  it was copied from Khanki (it is flagged).

- **FFC annual peaks match outflow**  with a median ratio of 0.99, which is a good sign the transcription is right.

- **PMD rainfall:**  120 stations, 1981 to 2015 only. Impossible days (like 31 February) are never stored. Station coordinates still need checking.

- **GloFAS**  is a model, not a measurement. It is only ever an input, and target-day values are labelled as not available at forecast time.

- **Sentinel-1**  passes every 6 to 12 days, so it misses peaks. Punjab water area includes rice paddies. Use it for mapping, not forecasting.

- **Units stay native:**  cusecs (cfs) for flow, feet for level, MAF for storage, and every column name says its unit (inflow_cfs, level_ft). Times are stored in UTC and shown in PKT.

# 5. The river network

![](media/context_for_team/image02.png)

Figure 2. The 21-node river graph with published travel times

| Node id | Name | River | Lat | Lon | WAPDA | FFC daily |
|---|---|---|---|---|---|---|
| tarbela | Tarbela | Indus | 34.09 | 72.69 | Yes | Yes |
| ghazi_barotha | Ghazi Barotha | Indus | 33.98 | 72.65 | Yes | No |
| jinnah | Jinnah (Kalabagh) | Indus | 32.92 | 71.52 | Yes | Yes |
| chashma | Chashma | Indus | 32.43 | 71.38 | Yes | Yes |
| taunsa | Taunsa | Indus | 30.51 | 70.85 | No | Yes |
| guddu | Guddu | Indus | 28.42 | 69.71 | No | Yes |
| sukkur | Sukkur | Indus | 27.68 | 68.85 | No | Yes |
| kotri | Kotri | Indus | 25.44 | 68.32 | No | Yes |
| warsak | Warsak | Kabul | 34.17 | 71.36 | Yes | No |
| nowshera | Nowshera | Kabul | 34.01 | 71.98 | No | Yes |
| mangla | Mangla | Jhelum | 33.14 | 73.64 | Yes | Yes |
| rasul | Rasul | Jhelum | 32.68 | 73.52 | No | Yes |
| marala | Marala | Chenab | 32.67 | 74.46 | No | Yes |
| khanki | Khanki | Chenab | 32.41 | 73.97 | No | Yes (2018+) |
| qadirabad | Qadirabad | Chenab | 32.32 | 73.69 | No | Yes |
| trimmu | Trimmu | Chenab | 31.14 | 72.15 | No | Yes |
| balloki | Balloki | Ravi | 31.22 | 73.86 | No | Yes |
| sidhnai | Sidhnai | Ravi | ~30.6 | ~72.1 | No | Yes |
| sulemanki | Sulemanki | Sutlej | 30.38 | 73.87 | No | Yes |
| islam | Islam | Sutlej | 29.83 | 72.55 | No | Yes |
| panjnad | Panjnad | Panjnad | 29.35 | 71.02 | No | Yes |

# 6. How we judge a forecast

- **The yardstick is persistence:**  'tomorrow equals the last reported value'. On a big, slow river it is very hard to beat.

- **pNSE**  = 1 - (model's squared error) / (persistence's squared error). 0 means as good as persistence, 1 is perfect, below 0 is worse. A pNSE of +0.3 means 30% less squared error than persistence.

- **Pass bars are written first.**  Before each experiment runs, we commit its question, data, folds, pass bar and a placebo (a fake version of the input) to git. A result only counts against that bar.

- **95% confidence intervals**  come from a 10-day block bootstrap (resampling 10-day chunks 1,000 times). 'Clearly better' means the whole interval is above 0.

- **Folds:**  rounds 1 and 2 left one year out at a time; from round 3 we tested forward in time on 2025 and 2026; the FFC benchmark leaves one flood season out at a time (9 seasons).

- **No future data, ever.**  Every value carries the time it became available, and tests check that a forecast never sees anything later.

![](media/context_for_team/image03.png)

Figure 3. Our pre-registered experiment protocol

# 7. Every experiment round, with the numbers

Rounds 1 to 6 used the WAPDA data (6 dam sites from July 2022). The frozen dataset is observations_4950843294d9.csv (309,427 rows, built 6 December 2026). Later work moved to the FFC data (19 nodes, 9 seasons).

## 7.1 Round 1: the first 12 questions (E0 to E11)

| ID | Question | Answer |
|---|---|---|
| E0 | What data exists, without leakage? | 6 nodes measured from July 2022; only 5 days at High or above |
| E1 | How good are simple baselines? | Ridge gains about +0.4 on the main stem, 0.03 to 0.2 at dams; LightGBM, trend and Muskingum do not beat it |
| E2 | Do neural sequence models help? | Pure networks about 0.1 on the main stem; ridge + network ties ridge |
| E3 | Does river topology help? | No: reversed and random graphs do as well |
| E4 | Where does rain help? | A little on the main stem (+0.02 to +0.05) |
| E5 | Can it forecast with a gauge dark? | Plain model collapses; fill-first keeps 0.3 to 0.4 |
| E6 | Are the ranges honest? | CMAL + AgACI best: 70-74% coverage at Low and above vs 61-64% raw (target 80%) |
| E7 | How much do observations correct a twin? | Gain 0.6 to 0.9 at lead 1, fading in 2 to 4 days; still worse than ridge |
| E8 | Does a regulation-aware routing model win? | No: 0.26 to 0.32 vs 0.45 for ridge |
| E9 | Can models go beyond the training range? | Trees cannot; peak weighting adds about +0.07 |
| E10 | Do foundation models (Chronos) help? | Zero-shot Chronos is about persistence |
| E11 | How does GloFAS compare? | No skill at 1 to 3 days at gauged nodes; missed the 2022 and 2025 peaks |
| EO-1 | Sentinel-1 water per reach | A mapping product, not a forecast input |

## 7.2 Round 2: realism checks (N2 to N10)

| ID | Question | Answer |
|---|---|---|
| N2 | What if the WAPDA sheet is a day late? | It costs more than any model gain: all 24 main-stem delay costs are significant |
| N3 | Does cross-validation flatter skill? | Yes: main-stem ridge at lead 2 scores 0.36 cross-validated but 0.23 forward in time |
| N4 | Can a hurdle model predict dam releases? | It ties ridge |
| N5 | Do flow-dependent intervals fix high flows? | No: the multiplier is about 1 |
| N6 | Whole system replayed in real time (2025, 2026) | About 10% better CRPS than persistence (0.906 and 0.896 of persistence); 80% ranges cover 79% / 74% of all days but only 62% / 55% at Low or above; fill-first rescues Chashma (+0.5 and +1.6) |
| N10 | Is Chronos fairly compared? | On equal inputs it equals an own-lags ridge |

## 7.3 Rounds 3 to 5: snow, rain forecasts, GloFAS prior (S1 to S4)

| ID | Idea | Cells passed | Verdict |
|---|---|---|---|
| S1 | ERA5 temperature, snow and melt features | 0 of 6 | Fails; the gain at Jinnah is matched by a placebo |
| S2 | Archived ECMWF rain forecasts | 1 of 6 | Fails; the passing cell also passes with shuffled rain |
| S3 | Ridge pulled toward a GloFAS-learned prior | 0 of 6 | Fails |
| S4 | Seasonal-change column from GloFAS | 0 of 6 | Fails |

## 7.4 Round 6: every remaining family (R1 to R8)

| ID | Idea | Cells passed | Verdict |
|---|---|---|---|
| R1 | Online learning (weekly refits) | 0 of 12 | Fails |
| R2 | Average ridge with persistence | 0 of 12 | Fails, and worse |
| R3 | Error correction | 0 of 12 | Fails |
| R4 | Pooling across series | 1 of 12 | Fails |
| R5 | Kernel ridge and analogues | 1 of 12 | Fails its bar, but kernel ridge is positive at every main-stem cell |
| R5C | Kernel ridge confirmation on 4 years | 3 of 6 confirmed | Chashma lead 1: +0.19, +0.14, +0.35, +0.36 (2022, 2024, 2025, 2026); days above 300k cfs give 65-80% of the gain |
| R6 | Reservoir full-pool switch | 0 of 8 | Fails |
| R7 | HBV snow and glacier model | 0 of 9 | Fails as a forecaster, though it simulates Tarbela inflow well (KGE 0.84, 0.85) |
| R8 | LSTM pretrained on GloFAS | 0 of 9 | Fails; Mangla lead 14 0.10 / 0.20 vs -0.13 / -0.15 from scratch |

## 7.5 Rerun on the FFC daily flows (B1 to B3, X3, R5F)

Once FFC daily flows were loaded (19 nodes, 9 seasons), we reran the key ideas on the bigger data.

| ID | Question | Result |
|---|---|---|
| B1 | Can a model turn GloFAS into a 'virtual gauge'? | MLP pNSE 0.75 vs raw GloFAS -0.10; above 0.6 at 16 of 19 nodes |
| B2 | Other learners for the same job | SVR 0.45, GPR 0.41, random forest 0.38 |
| B3 | Transfer to an ungauged node | 0.41 to 0.49 (area ratio best at 0.49) |
| X3 | Virtual gauges for reaches | 17 reaches, median 0.28; beats GloFAS-only at 7 of 17 |
| R5F | Kernel ridge on FFC | Chashma +0.07 in 8 of 9 seasons; Tarbela -0.08 and -0.13; 11 of 69 cells pass |

## 7.6 Rainfall and network-design side study (X1 to X9)

| ID | Result |
|---|---|
| X1 | Rain interpolation: ceiling correlation about 0.96; best model 0.68 |
| X1b | Nested kriging gains 0.053 to 0.056 mm |
| X2 | Gauge-placement rules are about as good as random |
| X3 | +0.18 / +0.24 below Jinnah and Chashma |
| X4 | Day offsets between sources are clean |
| X5 | Optimal network gain 0.25 mm; the real network reaches 34% of optimal |
| X6 | Mondrian conformal: 82% coverage overall, 64% on wet days, 48% in heavy rain |
| X7 | Heavy-rain probability: Brier skill 0.33 at 20 mm (AUC 0.95), 0.23 at 50 mm |
| X8 | Automatic kriging chosen as the default |
| X9 | Null result: about 50 km effective resolution |

# 8. The FFC flood-season benchmark: the 8 bets

This is the latest and biggest test (16 December 2026). We wrote eight bets with pass bars (experiments/ffc_benchmark/PLAN.md, committed first), then ran them leave-one-season-out over 9 FFC flood seasons (July to October 2014-2018 and 2020-2023).

| Bet | Pass bar | Result | Verdict |
|---|---|---|---|
| 1 Graph inputs | Graph ridge clearly beats own-lag ridge at lead 2 at half or more of the nodes with an upstream node | 7 of 13 | Pass |
| 2 Downstream barrages | Rising-limb pNSE at least +0.20 at lead 2, CI above 0, at 3 of 4 | Guddu +0.55, Sukkur +0.53, Kotri +0.34 pass; Taunsa +0.21 but CI crosses 0 | Pass |
| 3 Travel times | Best lag within 1 day of published at 4 of 6 reaches | 3 of 6 | Fail |
| 4 Flood onset | Hit rate at least 50% and false-alarm ratio at most 50% at lead 2 | 64 of 316 onsets warned (20%); 42 of 154 warnings false (27%) | Fail |
| 5 GloFAS input | Realistic GloFAS (to t-1) clearly improves lead-3 ridge at half or more of nodes | 10 of 18 | Pass |
| 6 Sentinel-1 area | AUC at least 0.75 at half or more of reaches with both classes | 6 of 13 (median 0.75); 11 of 13 when divided by covered fraction | Fail (by one) |
| 7 Dam releases | Lead-1 pNSE at least +0.10, CI above 0, at 2 of 3 dams | Tarbela +0.04, Mangla -0.12, Chashma -0.21 | Fail |
| 8 Intervals | 75-85% flood-day coverage at leads 1 and 2, width at most 1.5x plain | Best: flow-dependent 74% (lead 1), 69% (lead 2) | Fail |

Median pNSE across the 19 nodes (above 0 = beats persistence):

| Lead (days) | Climatology | Kernel ridge (graph) | Ridge (own lags) | Ridge (graph) |
|---|---|---|---|---|
| 1 | -7.35 | -6.22 | +0.03 | +0.14 |
| 2 | -1.96 | -1.65 | +0.09 | +0.19 |
| 3 | -0.98 | -0.81 | +0.12 | +0.23 |
| 5 | -0.31 | -0.22 | +0.19 | +0.28 |

![](media/context_for_team/image04.png)

Figure 4. Median skill by method and lead time

## 8.1 What the bets tell us

- **Upstream gauges are the signal.**  Graph ridge beats persistence at 13 of 19 nodes at lead 1 and 16 of 19 at lead 3. Adding upstream inputs helps most at lead 2 at Islam (+0.90 over own-lag ridge), Sukkur (+0.62) and Guddu (+0.39); Taunsa, Trimmu and Rasul get worse (Taunsa -0.87).

- **The lower Indus is where Darya is most useful.**  On rising limbs at lead 2: Guddu +0.55, Sukkur +0.53, Kotri +0.34, Taunsa +0.21 (but its interval crosses 0).

- **Flood onsets are hard.**  Only 20% of onsets were warned two days ahead, but 73% of warnings came near a real flood day: when it speaks it is usually right, it just speaks too rarely.

- **GloFAS helps as an input**  (lagged to the last known day) at 10 of 18 nodes: Islam +0.28, Panjnad +0.20, Nowshera +0.12, Chashma +0.10.

- **Satellite flood area tracks flood days**  (Marala-Khanki AUC 0.97) and passes at 11 of 13 reaches once divided by covered fraction; 6 reaches had no flood days to test.

- **Dam releases stay hard.**  Tarbela +0.11 at lead 2 and +0.18 at lead 3, but not at lead 1, and Mangla and Chashma are negative. Releases are human decisions.

- **Ranges are too narrow on flood days:**  the best method covers 74% (lead 1) and 69% (lead 2) against an 80% target. We must say this honestly in the UI.

| Barrage (lead 2) | All days | Rising limb | Peak days |
|---|---|---|---|
| Taunsa | -0.63 | +0.21 | +0.31 |
| Guddu | +0.62 | +0.55 | +0.57 |
| Sukkur | +0.66 | +0.53 | +0.61 |
| Kotri | -0.05 | +0.34 | -0.46 |

# 9. Planned next: the GNN travel-time bet (tonight)

The next bet is a graph neural network (GNN) that learns how long water takes to travel along each reach, instead of us fixing the lags by hand. It follows from bet 3, where the data showed faster travel than published on the upper reaches and slower travel to Kotri.

- **Status: planned for tonight. No code, plan or results exist in the repository yet.**

- It must follow the same protocol: write the question, pass bar and placebo in a PLAN.md and commit it before running; compare against graph ridge, which is the bar to beat (median pNSE +0.14 to +0.28).

- Remember E3: on the WAPDA data, reversed and random graphs did as well as the real one. A fair GNN bet should include a shuffled-graph placebo.

# 10. The paper draft

docs/PAPER_DRAFT.md (12 December 2026, commit 8ecbdc1): 'What can two and a half years of gauges teach a flood forecast? Pre-registered experiments on the regulated upper Indus'. Its main points:

- A simple ridge on upstream gauges is the model to beat; about 30 pre-registered ideas mostly failed their bars.

- Cross-validation flatters real-time skill (0.36 vs 0.23 at lead 2).

- Kernel ridge is confirmed only at Chashma lead 1, mostly on days above 300,000 cfs.

- Publication delay of one day costs more than any model gain.

- Intervals under-cover on flood days even after conformal correction.

- **To do:**  add the FFC benchmark (19 nodes, 9 seasons), which strengthens the graph-input story.

# 11. What is built and what is not

| Part | Status | Where |
|---|---|---|
| Ingestion for 6 sources + HydroRIVERS + Open-Meteo | Built and loaded | apps/backend/app/ingest/ |
| Database schema (13 tables, PostGIS) | Built | apps/backend/app/models/, alembic/ |
| Forecast research code (about 60 modules) | Built | apps/backend/app/forecast/ |
| Experiment reports | Done | apps/backend/experiments/reports/, experiments/ |
| Dashboard (map, schematic, panel, slider, results, sources) | Built on sample data | apps/frontend/ |
| REST API | Designed; routes folder empty | apps/backend/app/routes/ |
| Twin state, risk and alerts | Designed (M4) | SDS sections 5.3 to 5.6 |
| Scheduler and Docker deployment | Not decided / not built | ADR pending |

| Test suite | Files | Passed | Notes |
|---|---|---|---|
| Backend fast suite (pytest -m 'not integration') | 85 | 388 | 2 FFC parser files need pdfplumber in the venv |
| Backend integration tests | - | 57 (deselected) | Run against the dev database |
| Frontend (Vitest) | 3 | 9 | Time formatting, network, risk categories |

# 12. Where everything lives

## 12.1 The repository

GitHub: hasaanhameed/Darya. Data under data/ is git-ignored, so a fresh clone has none; ask for the files.

| Path | What is there |
|---|---|
| apps/backend/ | FastAPI service. Read apps/backend/CLAUDE.md first |
| apps/backend/app/ingest/<source> | One package per source: ffc, glofas, hydrorivers, imerg, openmeteo, pmd, sentinel1, wapda |
| apps/backend/app/forecast/ | As-of windows, models, intervals, metrics; reference/ holds thresholds, availability and river edges |
| apps/backend/experiments/ | configs/ (TOML), reports/ (E0-E11, N, S, R rounds, SUMMARY.md, leaderboard) |
| apps/backend/scripts/ | ingest_*, build_*, run_experiment_* jobs |
| apps/frontend/ | Next.js dashboard. Read DESIGN.md before UI work |
| experiments/ffc_benchmark/ | PLAN.md (the 8 bets), code, results CSVs, REPORT.md |
| experiments/FFC_RERUN.md | B1-B3, X3 and R5F on the FFC flows |
| experiments/novel_methods/, virtual_sensors/ | X1-X9 rain study; virtual-gauge experiments |
| docs/ | ARCHITECTURE, FLOW, DATA, DECISIONS, PROGRESS, EXPERIMENTS_PLAN, PLAN_ROUND2-6, PAPER_DRAFT, handovers/ |

## 12.2 Branches

| Branch | What it holds | State |
|---|---|---|
| main | Reviewed, merged work (PRs #11 and #12 merged) | Tracks origin/main |
| experiments | Shared experiment base (= origin/experiments) | Pushed |
| exp/new-nodes-rerun | FFC rerun on 19 nodes (B1-B3, X3, R5F) | 108 commits ahead of origin/experiments; not pushed |
| exp/ffc-benchmark | The 8 FFC bets (PLAN, code, results, REPORT) | 111 commits ahead of origin/experiments; not pushed |
| feat/novel-methods-experiments | X1-X9 rainfall study | 15 commits not pushed |
| feat/virtual-sensor-experiments | Virtual-gauge experiments | Pushed |
| feat/ffc-daily-flows, feat/wapda-backfill, feat/pmd-station-links | Data loaders | On the remote |
| feat/mid-defense-frontend, docs/handover-and-results-text | Dashboard and handover text | On the remote |

**Important:**  exp/ffc-benchmark and exp/new-nodes-rerun only exist on Ali's machine until they are pushed. Ask Ali before relying on them.

## 12.3 Documents on Ali's Desktop

| File | What it is |
|---|---|
| Darya_SRS_Detailed.docx / Darya_SRS.docx | Requirements (detailed, about 22 pages / short, 12 pages) |
| Darya_SDS_Detailed.docx / Darya_SDS.docx | Design (detailed, about 24 pages / short, 15 pages) |
| Darya_Presentation.pptx | 14-slide mid-defense deck |
| Darya_FFC_Benchmark_Results.docx | 5-page plain-language results of the 8 bets |
| Darya_Context_For_Team.docx | This document |

# 13. How to run things

| Task | Command (backend commands run from apps/backend) |
|---|---|
| Set up the backend | python -m venv .venv, then .venv\Scripts\activate, then pip install -r requirements.txt |
| Run the API | uvicorn app.main:app --reload (docs at /docs) |
| Fast tests | pytest -m "not integration" |
| Database migrations | alembic upgrade head |
| Load WAPDA / PMD | python -m scripts.ingest_wapda   /   python -m scripts.ingest_pmd  (both take --dry-run) |
| Build the frozen dataset | python -m scripts.build_forecast_dataset |
| Dashboard | From apps/frontend: npm run dev (http://localhost:3000), npm test, npm run lint, npm run build |

Secrets (database URL, Earth Engine, Copernicus, NASA) go in apps/backend/.env, which is never committed. Two FFC test files need pdfplumber installed in the venv to be collected.

# 14. Assumptions we made

| Assumption | Why it matters |
|---|---|
| WAPDA and FFC values for day d are known on the morning of d+1 (by 08:00 PKT) | Not yet verified with the agencies. If later, skill drops (N2) |
| IMERG Late arrives about 14 h after the UTC day; GloFAS is about 4 days behind; Sentinel-1 within 72 h | Sets what each forecast may use |
| FFC's dates are one day later than WAPDA's at the WAPDA dams (checked 2022, 2023) | Joins shift by one day |
| FFC thresholds stay as published (December 2026) | Categories depend on them |
| Node coordinates are approximate (about 0.05 degrees) | Catchments and reach shapes need checking |
| Dam releases are human decisions we cannot see in advance | Below-dam forecasts stay limited (bet 7) |
| Training on years after the test year (rounds 1-2) is an optimistic upper bound | Why we moved to forward testing (N3) |

# 15. Open items and next steps

| Item | Owner | Notes |
|---|---|---|
| Run the GNN travel-time bet (plan first, then run) | Team | Planned tonight; Section 9 |
| Add the FFC benchmark to the paper draft | Ali | Strongest new evidence |
| Push exp/ffc-benchmark and exp/new-nodes-rerun for review | Ali | Currently local only |
| Gauge data request (2015 onward) to FFD / WAPDA | Advisor | Would end the short-history problem |
| Load FFC 2012, 2013 (no dates) and 2019 (scanned) | Rohail | Hand transcription |
| Verify WAPDA publication time | Team via advisor | Assumption A-01 |
| Choose the job scheduler (ADR) | Team | Blocks automatic daily runs |
| Backend API scaffold and connect the frontend | Hasaan, Rohail | Milestone M4 |
| Re-run the WAPDA back-fill load | Ali | Code done, load not re-run |
| Check PMD station coordinates and extreme values | Rohail | Before modelling with PMD rain |
| Install pdfplumber in the venv | Anyone | Fixes 2 test files that fail collection |
| Choose the production forecast model | Ali, Rohail | Graph ridge leads; kernel ridge only at Chashma lead 1 |

## 15.1 Timeline

![](media/context_for_team/image05.png)

Figure 5. Milestones M1 to M5 (October 2026 to June 2027)

# 16. House rules

- **Never word anything as an official flood warning.**  Darya is a support tool; official warnings come from PMD-FFD and FFC.

- **Never modify raw files under data/.**  Write derived outputs to a separate folder.

- **Never commit data, .env files, credentials, satellite imagery or model weights.**

- **Write the pass bar before the run**  and report failures as honestly as successes.

- **No new framework or service without an ADR**  in docs/DECISIONS.md.

- **Commits**  use Conventional Commits (feat:, fix:, docs:, refactor:, test:, chore:), one logical change each. Branch off main; another member reviews before merge.

- **After a meaningful task,**  add a dated line to docs/PROGRESS.md.

# Appendix. Glossary

| Term | Meaning |
|---|---|
| Node / reach | A dam, barrage or gauge / the river between two nodes |
| Digital twin | A model of the river kept up to date from observations, with history, used to forecast |
| Persistence | 'Tomorrow equals the last reported value'; the yardstick |
| pNSE | Skill against persistence: 0 = same, 1 = perfect, below 0 = worse |
| Lead | Which unreported day a forecast is for (lead 1 = today, not yet reported) |
| Graph ridge | Linear regression using the node's own past flows plus upstream gauges |
| Kernel ridge | A non-linear version of ridge (RBF kernel) |
| Fill-first | When a gauge is missing, estimate it from the others before forecasting |
| Conformal (ACI, AgACI) | A method that widens or narrows the range after misses or hits |
| Placebo | A fake version of an input, to check a gain is real |
| Rising limb | Days when flow is climbing towards a flood peak |
| cfs / cusecs | Cubic feet per second, the native flow unit |
| WAPDA, FFC, PMD-FFD | Water and Power Development Authority; Federal Flood Commission; PMD Flood Forecasting Division |
| GloFAS, IMERG, Sentinel-1 | Modelled global river flow; satellite rainfall; radar satellite that sees water |
