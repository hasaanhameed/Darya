# Darya: full project context (for a reader with no prior knowledge)

As of 16 December 2026. Everything here comes from the repository and its committed reports. Nothing is invented. Where something is unknown or not yet done, this file says so.

## 1. What Darya is

- **What it is:** a final-year research prototype. It is a digital twin of the Indus river system in Pakistan, used for flood monitoring and short-range forecasting.
- **What it does:**
  - It collects river, rainfall and satellite data into one database.
  - It keeps a versioned state for each river reach.
  - It forecasts river flow 1–3 days ahead, with an uncertainty range.
  - It shows explained flood-risk levels on a web map.
- **What it is not:** an official warning service. Official warnings come from PMD-FFD and the Federal Flood Commission (FFC). No output may ever be worded as an official flood warning.
- **"Digital twin" here means three things:**
  1. A model of the river network.
  2. Kept updated from real observations, with every past state kept.
  3. Used to forecast.
- **Team:**
  - **M. Ali Mubashir:** data pipeline, baseline models, Python backend.
  - **Rohail Najmi:** satellite water detection, GNN model, Next.js dashboard.
  - **Hasaan Hameed:** database and cleaning, testing and evaluation, alerts and risk view.
- **Repository:** github.com/hasaanhameed/Darya. Every change goes on a branch off `main` and is reviewed by another member before merge.

## 2. Stack and status

- **Backend:** FastAPI (Python 3.14 venv), SQLAlchemy async with asyncpg, Alembic, and PostgreSQL with PostGIS (GeoAlchemy2).
- **Data and models:**
  - pandas, xarray, rasterio and GeoPandas for data.
  - scikit-learn for most models; PyTorch for the neural experiments.
- **Frontend:** Next.js, MapLibre (OpenFreeMap tiles), Tailwind 4, TanStack Query, Recharts and Vitest.
- **Decisions:** all are recorded as ADR-001 to ADR-052 in `docs/DECISIONS.md`. A new framework or service needs an ADR.

**Status of each part:**

| Part | Status |
|---|---|
| Ingestion for WAPDA, FFC (daily + peaks), PMD, GloFAS, IMERG, Sentinel-1, HydroRIVERS, Open-Meteo | Built and loaded |
| Database: 13 SQLAlchemy models | Built |
| Forecast research code: about 60 modules in `app/forecast` | Built |
| Experiment reports | Done |
| Dashboard (map, river schematic, reach panel, day slider, /results, /sources) | Built, runs on **sample data** only |
| REST API (`app/routes`) | Designed, **folder empty** (milestone M4) |
| Twin state, risk, alerts | Designed only (M4) |
| Job scheduler, Docker Compose deployment | Not decided / not built (ADR pending) |

**Tests:**
- Backend: 388 fast tests pass. 57 integration tests are deselected because they need the dev database.
- Two FFC test files fail collection because `pdfplumber` is missing from the venv.
- Frontend: 9 tests pass.

**Milestones:**
- M1 (Oct–Nov 2026): research and design.
- M2 (Dec 2026–Jan 2027): data and satellite. Done early.
- M3 (Feb–Mar 2027): models.
- M4 (Apr–May 2027): dashboard, API and integration.
- M5 (Jun 2027): testing and final demo.

## 3. Domain rules (must follow)

- **Native units:**
  - Flow is in cusecs (cfs = ft³/s), level in feet, storage in MAF.
  - Every field name carries its unit (`inflow_cfs`, `level_ft`, `discharge_m3s`, `rainfall_mm`, `flood_area_km2`).
  - Convert units only at defined boundaries.
- **Time:**
  - Store timestamps as timezone-aware UTC; display them in PKT (UTC+5).
  - Daily WAPDA values and PMD totals are stored as a `date`.
- **Provenance:** every observation has `source`, observed date, `ingested_at`, `flags` and `source_file`. Raw files under `data/` are never modified. Suspicious values are flagged, never deleted.
- **No future leakage:** forecasts and backtests use only data available at issue time.
- **Flood categories** follow FFC thresholds (Low → Exceptional) where a site has them.
- **Network:** a directed graph, upstream → downstream.
- **Never commit:** data, `.env`, credentials, imagery or model weights.
- **Commits:**
  - Conventional Commits, one logical change each.
  - Never commit or push without the user's permission.
  - Ali's experiment branches: experiment branch only (never main), commit as alixleviX, no AI attribution lines.

## 4. Forecast timing (ADR-031)

- A forecast is issued at **08:00 PKT (03:00 UTC) on day T**.
- WAPDA and FFC values for day d are assumed known on the morning of d+1. This is **not yet verified** with the agencies.
- **Lead 1 = day T, lead 2 = T+1, lead 3 = T+2.** These are the next three unreported days.
- **Persistence** = the last reported value (day T−1). This is the yardstick.

**Availability table** (`app/forecast/reference/data_availability.csv`):

| Source | When a value is usable |
|---|---|
| WAPDA | Next day by 08:00 PKT (assumed) |
| IMERG Late | About 14 h after the UTC day ends |
| GloFAS | About 4 days behind; target-day values are labelled "not available at issue time" (ADR-045) |
| Sentinel-1 | 72 h after the pass day (assumed) |

## 5. River network: 21 nodes, 20 directed reaches

**Main stem and tributaries:**
- **Indus:** Tarbela → Ghazi Barotha → Jinnah → Chashma → Taunsa → Guddu → Sukkur → Kotri.
- **Kabul:** Warsak → Nowshera → joins the Indus between Ghazi Barotha and Jinnah.
- **Jhelum:** Mangla → Rasul → Trimmu.
- **Chenab:** Marala → Khanki → Qadirabad → Trimmu → Panjnad.
- **Ravi:** Balloki → Sidhnai → Panjnad.
- **Sutlej:** Sulemanki → Islam → Panjnad.
- **Panjnad** → joins the Indus between Taunsa and Guddu.

**Measurement coverage:**
- **WAPDA daily, all year:** 6 sites. These are Tarbela, Ghazi Barotha, Jinnah, Chashma, Warsak and Mangla.
  - Ghazi Barotha's WAPDA flow is the power-channel flow, so it is never scored.
- **FFC daily, flood season:** 19 nodes. Ghazi Barotha and Warsak have no FFC daily data.

**Node coordinates (approximate, about 0.05°):**

| Node | Lat | Lon |
|---|---|---|
| Tarbela | 34.09 | 72.69 |
| Ghazi Barotha | 33.98 | 72.65 |
| Jinnah | 32.92 | 71.52 |
| Chashma | 32.43 | 71.38 |
| Taunsa | 30.51 | 70.85 |
| Guddu | 28.42 | 69.71 |
| Sukkur | 27.68 | 68.85 |
| Kotri | 25.44 | 68.32 |
| Warsak | 34.17 | 71.36 |
| Nowshera | 34.01 | 71.98 |
| Mangla | 33.14 | 73.64 |
| Rasul | 32.68 | 73.52 |
| Marala | 32.67 | 74.46 |
| Khanki | 32.41 | 73.97 |
| Qadirabad | 32.32 | 73.69 |
| Trimmu | 31.14 | 72.15 |
| Balloki | 31.22 | 73.86 |
| Sidhnai | ~30.6 | ~72.1 |
| Sulemanki | 30.38 | 73.87 |
| Islam | 29.83 | 72.55 |
| Panjnad | 29.35 | 71.02 |

**FFC flood thresholds** (cfs at which each category starts):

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

## 6. Data loaded (about 870,000 rows in total)

| Source | Provides | Unit | Coverage | Rows | Table |
|---|---|---|---|---|---|
| WAPDA Hydel Synopsis | Dam level, inflow, outflow | ft, cfs | 6 sites, Jul 2022–Oct 2026 | 7,668 | `daily_observations` |
| FFC annual reports (daily) | Inflow, outflow, level | cfs, ft | 19 nodes, Jul–Oct 2014–18 and 2020–23 | 20,237 | `ffc_daily_flows` |
| FFC peak tables | Yearly peak flow and date | cfs | 19 nodes, 2010–2025 | 302 | `ffc_annual_peaks` |
| PMD rainfall | Daily gauge rain | mm | 120 stations, 1981–2015 | 651,552 | `pmd_rainfall` (+ `rain_stations`, 623 links in `rain_station_nodes`) |
| GloFAS v4.0 | Modelled discharge | m³/s | 21 nodes, 2015–Nov 2026 | 91,182 | `glofas_discharge` |
| GPM IMERG Late V07 | Catchment and local rain | mm | 21 nodes, 2015–Nov 2026 | 91,266 | `imerg_rainfall` |
| Sentinel-1 SAR | Water and flood area per reach | km² | 20 reaches, Jun–Oct 2022–26 | 4,245 | `sentinel1_reach_water` (+ 3,655 scenes) |

Open-Meteo ERA5-Land and archived ECMWF forecasts are experiment-only files (ADR-047).

**Key table columns:**

- **`nodes`:** `id`, `name`, `river`, `lat`, `lon`.
- **`reaches`:** `id` (`up_down`), `upstream_node_id`, `downstream_node_id`, `river`, `ends_at`, `length_km`, `strip_area_km2`, `buffer_km`, `centerline` (MultiLineString), `strip` (MultiPolygon).
- **`daily_observations`:** `node_id`, `observed_on` (date), `source`, `level_ft`, `inflow_cfs`, `outflow_turbine_cfs`, `outflow_other_cfs`, `outflow_total_cfs` (the trusted figure), `irrigation_indent_raw`, `flags[]`, `source_file`, `sheet`, `ingested_at`.
- **`ffc_daily_flows`:** `node_id`, `observed_on`, `reading_time`, `level_ft`, `inflow_cfs` (U/S), `outflow_cfs` (D/S), `flags`, `source_file`, `page`, `ingested_at`.
- **`ffc_annual_peaks`:** `node_id`, `year`, `peak_cfs`, `peak_on`, `peak_raw`, `date_raw`, `report_edition`, `flags`, `source_file`, `source_page`.
- **`glofas_discharge`:** `node_id`, `observed_on`, `discharge_m3s`, `product_type`, `system_version`.
- **`imerg_rainfall`:** `node_id`, `observed_on`, `catchment_rainfall_mm`, `local_rainfall_mm`, `run`, `version_label`.
- **`pmd_rainfall`:** `station_id`, `observed_on`, `rainfall_mm`, `rainfall_raw`, `sheet_row`.
- **`sentinel1_reach_water`:** `reach_id`, `pass_id`, `acquired_at`, `scene_ids`, `covered_fraction`, `valid_area_km2`, `water_area_km2`, `permanent_water_km2`, `flood_area_km2`, `threshold_db`, `method_version`.

**Data quirks:**

- **WAPDA:**
  - Parse only the per-day sheets. "Summary" and "Monthly" sheets are untrustworthy.
  - "-" means missing, never zero.
  - Missing days are back-filled from the "last year" columns and flagged `from_last_year_column`. The code is done but the load has not been re-run.
- **FFC:**
  - At Tarbela, Chashma and Mangla, FFC's date is **one day later** than WAPDA's (checked for 2022 and 2023). Shift before joining.
  - 2014–2017 have 18 nodes (no Khanki). 2018 ends on 15 October.
  - **2012 and 2013 (no dates) and 2019 (scanned) are not loaded.**
  - The Panjnad outflow for July 2022 is copied from Khanki. It is flagged; do not use it.
  - NIL means 0; "-" and NR mean empty.
  - Annual peaks match outflow with a median ratio of 0.99.
- **PMD:**
  - Impossible days (such as 31 Feb) are never stored.
  - Station coordinates and extreme values are not yet verified.
- **GloFAS:** only ever an input, never a target. It has no skill at 1–3 days at gauged nodes.
- **Sentinel-1:**
  - Method: 10 km reach strips, Otsu threshold near the river edge (fallback −16 dB), minus JRC permanent water (seasonality ≥ 10 months).
  - Revisits every 6–12 days, so it misses peaks. Punjab values include rice paddies.
  - It is a mapping product, not a forecast input.

## 7. How results are judged

- **pNSE** = 1 − SSE(model) / SSE(persistence).
  - 0 means as good as persistence; 1 is perfect; below 0 is worse.
- **Pre-registration:** before every run, the question, data, folds, pass bar and a placebo control are committed (`PLAN.md`). A result counts only against that bar. Failures are reported too.
- **Confidence intervals:** 95% from a 10-day block bootstrap with 1,000 resamples. "Clearly better" means the whole interval is above 0.
- **Rounds 1–6:**
  - Frozen dataset: `observations_4950843294d9.csv` (309,427 rows, built 6 Dec 2026; rebuild with `python -m scripts.build_forecast_dataset`).
  - Folds per ADR-033: test years 2022 and 2025, supplementary years 2023, 2024 and 2026.
  - From round 3 on, testing is forward in time on 2025 and 2026.
  - A cell passes if its gain is ≥ +0.03 at leads 1–3, or ≥ +0.05 at leads 7 and 14, with the confidence interval above 0.
- **FFC benchmark:** leave-one-season-out over 9 seasons (Jul–Oct 2014–18 and 2020–23).
- **Interval method** (`conformal.py`):
  - Adaptive conformal inference: alpha_t += gamma·(alpha − miss), with gammas 0.005, 0.01, 0.02 and 0.05.
  - The width is a quantile of the last 90 known scores.
  - AgACI mixes the gammas by discounted pinball loss.
  - Only observations already known at issue time are used.

## 8. Every experiment, with its numbers

### Round 1 (E0–E11, WAPDA data)

| ID | Question | Answer |
|---|---|---|
| E0 | What data exists without leakage? | 6 nodes measured from Jul 2022; only 5 days at High or above |
| E1 | Simple baselines | Ridge gains about +0.4 on the main stem and 0.03–0.2 at dams. LightGBM, trend, climatology and Muskingum do not beat it |
| E2 | Neural sequence models | Pure networks about 0.1 on the main stem; ridge + network ties ridge |
| E3 | Does topology help? | No. Reversed and random graphs do as well |
| E4 | Rain | +0.02 to +0.05 on the main stem; only future rain (an upper bound) helps clearly |
| E5 | Gauges dark | The plain model collapses; fill-first and node dropout keep 0.3–0.4 with one gauge lost |
| E6 | Honest ranges? | CMAL + AgACI is best: 70–74% coverage at Low and above, vs 61–64% raw (target 80%) |
| E7 | Observation correction of a twin | Gain 0.6–0.9 at lead 1, fading in 2–4 days; still worse than ridge |
| E8 | Regulation-aware routing | No: 0.26–0.32 vs 0.45 for ridge; matches ridge when given the true releases |
| E9 | Beyond the training range | Trees cannot; peak weighting adds about +0.07 |
| E10 | Foundation model (Chronos) | Zero-shot is about persistence |
| E11 | GloFAS | No skill at 1–3 days at gauged nodes; missed the 2022 and 2025 peaks |
| EO-1 | Sentinel-1 per reach | A mapping product |

### Round 2 (N2–N10)

| ID | Question | Answer |
|---|---|---|
| N2 | WAPDA sheet one day late | Costs more than any model gain; all 24 main-stem delay costs are significant |
| N3 | Does cross-validation flatter skill? | Main-stem ridge at lead 2: 0.36 cross-validated vs 0.23 forward in time |
| N4 | Hurdle model for releases | Ties ridge |
| N5 | Flow-dependent intervals | The multiplier is about 1; keep CMAL + AgACI |
| N6 | Whole system replayed for 2025 and 2026 | CRPS 0.906 and 0.896 of persistence (about 10% better). 80% ranges cover 79% and 74% of all days, but only 62% and 55% at Low or above. Fill-first rescues Chashma when Tarbela is dark (+0.5 and +1.6) |
| N10 | Chronos vs own-lags ridge | Indistinguishable on equal inputs |

### Rounds 3–5 (S1–S4): nothing cleared its bar

| ID | Idea | Cells passed | Note |
|---|---|---|---|
| S1 | ERA5 temperature, snow and melt features | 0 of 6 | The Jinnah gain is matched by a placebo |
| S2 | ECMWF rain forecasts | 1 of 6 | Not forecast-specific; it also passes with shuffled rain |
| S3 | Ridge with a prior learned from GloFAS | 0 of 6 | Fails |
| S4 | Seasonal-change column from GloFAS | 0 of 6 | Fails |

### Round 6 (R1–R8)

| ID | Idea | Cells passed | Note |
|---|---|---|---|
| R1 | Online learning | 0 of 12 | Fails |
| R2 | Combining ridge with persistence | 0 of 12 | Fails, and worse |
| R3 | Error correction | 0 of 12 | Fails |
| R4 | Pooling across series | 1 of 12 | Fails |
| R5 | Kernel ridge (RBF) and analogues | 1 of 12 | Kernel ridge is positive at every main-stem cell |
| **R5C** | Kernel ridge confirmation | **3 of 6 confirmed** | See the table below |
| R6 | Full-pool reservoir switch | 0 of 8 | Fails |
| R7 | HBV snow and glacier model | 0 of 9 | Simulates Tarbela inflow well (KGE 0.84 and 0.85) but does not forecast |
| R8 | LSTM pretrained on GloFAS | 0 of 9 | Mangla lead 14: 0.10 / 0.20 vs −0.13 / −0.15 from scratch |

**R5C confirmation (gain over ridge):**

| Cell | 2022 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Chashma lead 1 | +0.19 | +0.14 | +0.35 | +0.36 |
| Tarbela outflow lead 3 | +0.15 | +0.05 | +0.09 | +0.12 |
| Tarbela outflow lead 7 | +0.22 | +0.13 | +0.24 | +0.35 |

At Chashma, days above 300k cfs give 65–80% of the gain.

### FFC rerun (`experiments/FFC_RERUN.md`, 19 nodes, 9 seasons)

- **B1, GloFAS → "virtual gauge":** MLP 0.75 vs raw GloFAS −0.10; above 0.6 at 16 of 19 nodes.
- **B2, other learners:** SVR 0.45, GPR 0.41, random forest 0.38.
- **B3, transfer to an ungauged node:** 0.41–0.49 (area ratio best at 0.49).
- **X3, virtual gauges for reaches:** 17 reaches, median 0.28; beats GloFAS-only at 7 of 17.
- **R5F, kernel ridge on FFC:** Chashma +0.07 in 8 of 9 seasons; Tarbela −0.08 and −0.13; 11 of 69 cells pass.

### Rainfall and network side study (X1–X9, `experiments/novel_methods`)

- **X1:** ceiling correlation about 0.96; best model 0.68.
- **X1b:** nested kriging gains 0.053–0.056 mm.
- **X2:** placement rules are about as good as random.
- **X3:** +0.18 / +0.24 below Jinnah and Chashma.
- **X4:** day offsets are clean.
- **X5:** gain 0.25 mm; the real network reaches 34% of optimal.
- **X6:** Mondrian conformal covers 82% overall, 64% on wet days and 48% in heavy rain.
- **X7:** Brier skill 0.33 at 20 mm (AUC 0.95) and 0.23 at 50 mm.
- **X8:** automatic kriging chosen.
- **X9:** null result; about 50 km effective resolution.

## 9. FFC flood-season benchmark: the 8 bets (latest, 16 Dec 2026)

The plan was committed first in `experiments/ffc_benchmark/PLAN.md`. The results are in `REPORT.md`.

| Bet | Pass bar | Result | Verdict |
|---|---|---|---|
| 1 Graph inputs | Graph ridge clearly beats own-lag ridge at lead 2 at ≥ half of the nodes that have an upstream node | 7 of 13 | Pass |
| 2 Downstream barrages | Rising-limb pNSE ≥ +0.20 at lead 2, CI > 0, at 3 of 4 | Guddu +0.55, Sukkur +0.53, Kotri +0.34 pass; Taunsa +0.21 but its CI crosses 0 | Pass |
| 3 Travel times | Best lag within 1 day of the published lag at 4 of 6 reaches | 3 of 6 | Fail |
| 4 Flood onset | Hit rate ≥ 50% and false-alarm ratio ≤ 50% at lead 2 | 64 of 316 onsets warned (20%); 42 of 154 warnings false (27%) | Fail |
| 5 GloFAS input | Realistic GloFAS (up to t−1) clearly improves lead-3 ridge at ≥ half of nodes | 10 of 18 | Pass |
| 6 Sentinel-1 area | AUC ≥ 0.75 at ≥ half of the reaches that have both classes | 6 of 13 (median 0.75); 11 of 13 when divided by covered fraction | Fail (by one) |
| 7 Dam releases | Lead-1 pNSE ≥ +0.10, CI > 0, at 2 of 3 dams | Tarbela +0.04, Mangla −0.12, Chashma −0.21 | Fail |
| 8 Intervals | 75–85% flood-day coverage at leads 1 and 2, width ≤ 1.5× plain | Best: flow-dependent 74% (lead 1), 69% (lead 2) | Fail |

**Median pNSE across the 19 nodes:**

| Lead (days) | Climatology | Kernel ridge (graph) | Ridge (own lags) | Ridge (graph) |
|---|---|---|---|---|
| 1 | −7.35 | −6.22 | +0.03 | +0.14 |
| 2 | −1.96 | −1.65 | +0.09 | +0.19 |
| 3 | −0.98 | −0.81 | +0.12 | +0.23 |
| 5 | −0.31 | −0.22 | +0.19 | +0.28 |

**What else the benchmark showed:**
- Graph ridge beats persistence at 13 of 19 nodes at lead 1 and 16 of 19 at lead 3.
- **Upstream inputs:**
  - Largest gains over own-lag ridge at lead 2: Islam +0.90, Sukkur +0.62, Guddu +0.39.
  - They make Taunsa, Trimmu and Rasul worse (Taunsa −0.87).
- **Barrages at lead 2** (pNSE, with 95% CI where available):

  | Barrage | All days | Rising limb | Peak days |
  |---|---|---|---|
  | Taunsa | −0.63 (−3.86, 0.68) | +0.21 (−0.36, 0.65) | +0.31 (−0.22, 0.72) |
  | Guddu | +0.62 | +0.55 | +0.57 |
  | Sukkur | +0.66 (0.47, 0.82) | +0.53 (0.25, 0.81) | +0.61 (0.40, 0.82) |
  | Kotri | −0.05 | +0.34 | −0.46 |

  Guddu and Sukkur keep +0.4 to +0.7 out to lead 5. This is the strongest result.
- **Travel times** (published days vs best lag in the data):

  | Reach | Published | Best lag |
  |---|---|---|
  | Tarbela / Ghazi Barotha → Jinnah | 3 | 1 |
  | Jinnah → Chashma | 0.5 | 1 |
  | Chashma → Taunsa | 2.5 | 2 |
  | Taunsa → Guddu | 4 | 2 |
  | Guddu → Sukkur | 1 | 1 |
  | Sukkur → Kotri | 3 | 6 |

  Travel is faster than published upstream and slower to Kotri.
- **Flood onset:** 73% of warnings came near a real flood day.
- **GloFAS as an input:** Islam +0.28, Panjnad +0.20, Nowshera +0.12, Chashma +0.10.
- **Sentinel-1:** Marala–Khanki AUC 0.97; 6 reaches had no flood days.
- **Tarbela:** +0.11 at lead 2 and +0.18 at lead 3.
- **Intervals** (all-day / flood-day coverage):

  | Lead | Method | All days | Flood days |
  |---|---|---|---|
  | 1 | Plain | 80% | 70% |
  | 1 | Flow-dependent | 79% | 74% |
  | 1 | Adaptive conformal | 80% | 72% |
  | 2 | Plain | 79% | 64% |
  | 2 | Flow-dependent | 79% | 69% |
  | 2 | Adaptive conformal | 81% | 68% |

**Overall conclusion of all rounds:**
- A simple ridge regression on upstream gauges, predicting the log change from the last known flow (ADR-039), is very hard to beat. About 30 pre-registered ideas mostly failed their bars.
- Real skill is concentrated on the lower Indus.
- Dam releases are human decisions and stay hard to forecast.
- Intervals under-cover on flood days.

## 10. Paper draft

- **Where:** `docs/PAPER_DRAFT.md`, 12 Dec 2026, commit 8ecbdc1.
- **Title:** "What can two and a half years of gauges teach a flood forecast? Pre-registered experiments on the regulated upper Indus".
- **Built on:**
  - Ridge as the model to beat.
  - N3: cross-validation vs forward skill.
  - R5C: kernel ridge at Chashma.
  - N2: publication delay.
  - N6: intervals.
  - R7 and R8.
- **Not yet in it:** the FFC benchmark.

## 11. Planned next: GNN travel-time bet (tonight)

- **The idea:** a graph neural network that learns per-reach travel times instead of using fixed lags. It is motivated by bet 3.
- **Status:** nothing for it exists in the repository yet (no plan, code or results).
- **It should:**
  - follow the protocol (commit the PLAN.md with its bar and placebo first);
  - beat graph ridge (median +0.14 to +0.28);
  - include a shuffled-graph placebo, because E3 found that random graphs did as well as the real one.

## 12. Repository map

| Path | Contents |
|---|---|
| `apps/backend/app/core` | Settings and async DB engine |
| `apps/backend/app/models` | 13 tables |
| `apps/backend/app/ingest/<source>` | ffc, glofas, hydrorivers, imerg, openmeteo, pmd, sentinel1, wapda |
| `apps/backend/app/forecast` | asof_window, long_table, panel, ffc_panel, folds, forward_evaluation, baselines, tabular, nonlinear_models, neural_models, transfer_lstm, cmal_model, routing_model, hbv_model, conformal, flow_scaled_interval, metrics, paired_scores, evaluation, preregistered_bar, system_backtest; `reference/` holds data_availability.csv, ffc_flood_thresholds.csv, node_types.csv and river_edges.csv |
| `apps/backend/app/routes` | Empty (API is planned) |
| `apps/backend/scripts` | ingest_*, build_*, run_experiment_* |
| `apps/backend/experiments` | configs/ (TOML), reports/ (E0–E11, N, S, R, SUMMARY.md, leaderboard) |
| `apps/backend/tests` | pytest suite mirroring `app/` |
| `apps/frontend` | Next.js dashboard (read DESIGN.md first) |
| `experiments/` | ffc_benchmark/, FFC_RERUN.md, novel_methods/, virtual_sensors/ |
| `docs/` | ARCHITECTURE, FLOW, DATA, DECISIONS, PROGRESS, EXPERIMENTS_PLAN, PLAN_ROUND2–6, PAPER_DRAFT, handovers/ |

## 13. Branches

| Branch | Holds | State |
|---|---|---|
| main | Reviewed work (PRs #11 and #12 merged) | Tracks origin/main |
| experiments | Shared experiment base | Pushed (checked out in C:\Darya) |
| exp/new-nodes-rerun | FFC rerun (B1–B3, X3, R5F), head dc1d8f5 | 108 commits ahead of origin/experiments, **not pushed** |
| exp/ffc-benchmark | The 8 bets: 7f0f9a8 plan, 895a274 code and results, d883890 report | 111 commits ahead, **not pushed** |
| feat/novel-methods-experiments | X1–X9 | 15 commits **not pushed** |
| feat/virtual-sensor-experiments | Virtual gauges | Pushed |
| feat/ffc-daily-flows, feat/wapda-backfill, feat/pmd-station-links, feat/mid-defense-frontend, docs/handover-and-results-text | Loaders, dashboard, handover | On the remote |

## 14. Commands

**Backend** (run from `apps/backend`):
- Set up: `python -m venv .venv`, then `.venv\Scripts\activate`, then `pip install -r requirements.txt`.
- Run the API: `uvicorn app.main:app --reload`.
- Fast tests: `pytest -m "not integration"`.
- Migrations: `alembic upgrade head`.
- Load data: `python -m scripts.ingest_wapda` and `python -m scripts.ingest_pmd` (both take `--dry-run`).
- Frozen dataset: `python -m scripts.build_forecast_dataset`.

**Frontend** (run from `apps/frontend`): `npm run dev` (http://localhost:3000), `npm test`, `npm run lint`, `npm run build`.

**Secrets** go in `apps/backend/.env`, which is never committed.

## 15. Assumptions

1. WAPDA and FFC values for day d are known on the morning of d+1 by 08:00 PKT. This is unverified. If it is later, skill drops (N2).
2. IMERG arrives in about 14 h, GloFAS is about 4 days behind, and Sentinel-1 is usable within 72 h.
3. FFC's date is +1 day vs WAPDA at Tarbela, Chashma and Mangla (checked for 2022 and 2023).
4. FFC thresholds stay as published (Dec 2026).
5. Node coordinates are approximate (about 0.05°).
6. Dam releases are unknowable human decisions.
7. The early rounds' cross-validation (training on years after the test year) is an optimistic upper bound.

## 16. Open items

- Run the GNN travel-time bet.
- Add the FFC benchmark to the paper.
- Push exp/ffc-benchmark, exp/new-nodes-rerun and feat/novel-methods-experiments.
- Gauge-data request (2015 onward) to FFD and WAPDA.
- Load FFC 2012, 2013 and 2019.
- Verify WAPDA publication time.
- Scheduler ADR.
- Backend API scaffold, and connect the frontend to it.
- Twin, risk and alert modules (alert rules are still to be decided).
- Re-run the WAPDA back-fill load.
- Check PMD coordinates and extreme values.
- Install pdfplumber in the venv.
- Choose the production model. Graph ridge + fill-first + adaptive conformal intervals is the leading candidate; kernel ridge only at Chashma lead 1.
