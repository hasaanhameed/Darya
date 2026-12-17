# Progress

This file tracks where the project stands.

**How to use it**
- Add log entries at the **top** of the Log section, with a date and your name.
- Keep each entry to one or two lines: what was done, plus a link or path if useful.
- Update the milestone status when it changes.
- Record decisions in `docs/DECISIONS.md`, not here.

## Milestones
| # | Phase | Dates | Deliverables | Status |
|---|---|---|---|---|
| M1 | Research and design | Oct – Nov 2026 | Literature review, confirmed data sources, system design, data request sent | In progress |
| M2 | Data and satellite pipeline | Dec 2026 – Jan 2027 | Working data collection, database, first water detection, simple end-to-end demo, FYP-I report | Not started |
| M3 | Forecasting models | Feb – Mar 2027 | Baseline models, trained GNN, first comparison results | Not started |
| M4 | Dashboard and integration | Apr – May 2027 | Next.js dashboard, risk view and alerts, all modules connected | Not started |
| M5 | Testing and final demo | Jun 2027 | Final evaluation, user feedback, final report, live demo | Not started |

The first priority is a thin end-to-end slice: one river, one data source of each type, basic water detection, a simple forecast and a basic map. After that, each part is improved on its own. The team works in two-week iterations, with an advisor review at the end of each one.

## Ownership
| Member | Data and satellite | Forecasting models | Web platform |
|---|---|---|---|
| M. Ali Mubashir | Data collection pipeline | Baseline models | Python backend |
| Rohail Najmi | Satellite water detection | GNN model | Next.js dashboard |
| Hasaan Hameed | Database and cleaning | Testing and evaluation | Alerts and risk view |

## Next up
- [ ] Send the historical gauge data request (2015 onward) to FFD/WAPDA through our advisor
- [ ] Confirm the data sources and access accounts: Copernicus EWDS, CDSE or Planetary Computer, NASA Earthdata
- [ ] Decide on the scheduler ADR that blocks M2 (PostGIS and the Sentinel-1 platform are decided: ADR-026, ADR-027)
- [ ] Scaffold the backend (FastAPI app, settings, DB connection, Alembic)
- [x] Frontend for the mid defense, on sample data: day slider, station panel, flood water, rain, forecast results and data pages
- [ ] Frontend: connect to the API (paths in `apps/frontend/README.md`)
- [x] Write the WAPDA parser and load Jul 2022 – Oct 2026 into PostgreSQL
- [ ] WAPDA back-fill from the "last year" columns (467 missing days, see `docs/DATA.md`)
- [x] Satellite and model ingestion phase 0: all nodes seeded, geo libraries, ADR-019/020
- [x] FFC daily flows (issue #7): flood seasons 2014–2018 and 2020–2023 into `ffc_daily_flows`
- [ ] FFC daily flows: 2012 and 2013 (pages without dates) and 2019 (scan)
- [x] Phase 1: GloFAS v4.0 reanalysis (2015 onward) into `glofas_discharge`
- [x] Phase 2: IMERG Late catchment rainfall into `imerg_rainfall`
- [x] Phase 3: Sentinel-1 water extent per reach into `sentinel1_reach_water`
- [x] PMD rainfall: load 1981–2015 into `rain_stations` and `pmd_rainfall` (branch `feat/pmd-rainfall-ingestion`)
- [ ] PMD rainfall: manual check of the 5 `extreme_rainfall` values and the review files in `data/pmd/processed/`
- [ ] PMD rainfall: link each station to the node catchments (ADR-022), replacing the hand-made `basin` tag
- [ ] **Before modelling with PMD rainfall:** verify station coordinates and basin tags in `app/ingest/pmd/rain_stations.csv`, and ask PMD about the rainfall-day window and trace codes (checklist in `docs/DATA.md`, PMD section)
- [ ] Discuss the data-source review findings below as a team, and record what we accept in `docs/DECISIONS.md`

## Data-source review: open findings (2026-11-10)
An independent review checked the planned sources (table in `docs/DATA.md`). Nothing is a wrong choice, but there are gaps: Indus summer flow is driven mostly by **snow and glacier melt** and by **dam operations**, and our list mostly covers rainfall and satellite images. **These are suggestions, not decisions.** Some claims are still unverified (Sentinel-1 coverage over Pakistan, whether FFD/IRSA archives exist).
- **Add weather forecasts and melt data.** IMERG only shows rain that has already fallen. Candidates: ECMWF open forecasts (rain and temperature for the next days, free since 2025), ERA5-Land temperature history, and VIIRS snow cover.
- **Use GloFAS carefully.** It is weak below the dams, where flow depends on release decisions. Use it mainly for the rivers flowing *into* the dams (above Tarbela, Kabul, Jhelum and Chenab inflows). Use the same GloFAS version for training and live runs, and never feed values a live system wouldn't have yet.
- **Training history is our biggest weakness.** WAPDA starts in 2022, and 2022 and 2025 are held out, leaving about 3 monsoons to train on. More measured history from FFD or IRSA reports is the best fix, so the data request is urgent.
- **Sentinel-1 is for flood mapping, not forecasting.** Its 6-day repeat only started in mid-2026; the 2022 flood had about 14 passes in 6 weeks.
- **Copernicus GFM** publishes free flood maps from every Sentinel-1 image since 2015. Use it as a benchmark and for its masks.
- **Build the ~20-node river graph by hand,** including link canals, which HydroRIVERS doesn't have. Use HydroRIVERS only to check it.
- **JRC's normal-water map ends in 2021.** Use its seasonal layer, or a dry-season Sentinel-1 image instead.
- **For the later water-detection model,** consider Kuro Siwo, which is much larger than Sen1Floods11.

## Log
- **2026-12-17** (Rohail): The gauge-off estimate now also reads the water released directly upstream (ADR-059). Rasul's typical error falls from 48% to 19% and Kotri's from 31% to 16%. Run `python -m scripts.build_gauge_off` again, then restart the API.
- **2026-12-17** (Hasaan): New logo: a waterline "Darya" wordmark in the header and a matching tab icon (`apps/frontend/DESIGN.md`, Logo).
- **2026-12-17** (Rohail): Station and river stretch cards list the next 3 days as numbers: forecast, actual and difference. The day slider starts on 7 July, the first day a forecast is possible (restart the API). The logo is bigger and brighter, a switched-off gauge is a red circle, and the map background loads again by itself after a dropped connection.
- **2026-12-17** (Rohail): All 19 FFC gauges can now be switched off on the map, the station card gives the estimate's typical error, and the Model performance page lists every result, good and bad (ADR-058). Run `python -m scripts.build_gauge_off` again (about 2 minutes), then restart the API. Play now moves at an even pace: the API looks values up directly, and loading no longer adds to each day's time.
- **2026-12-17** (Rohail): The replay leaves out the 31 Aug 2022 row that FFC copied from 1 Aug at four stations (ADR-057, issue #13; the database is unchanged), and the river stretch card gives the real reason for a missing forecast. Restart the API to pick it up.
- **2026-12-17** (Rohail): Simpler station card: the forecast score table is gone (overall scores stay on Model performance), and days without a forecast now give the real reason. Guddu has no forecast on 54 of the 123 replay days, Trimmu 48 and Khanki 45.
- **2026-12-17** (Rohail): Gauge-off simulation on the map (ADR-056): switch off Taunsa, Guddu or Sukkur from the box on the map to compare Darya's estimate with the real readings and see the forecasts it changes. Run `python -m scripts.build_gauge_off` once, then restart the API.
- **2026-12-17** (Rohail): Ran experiment V1 on 2022 and 2023. It **failed** its pass rule: the four upper gauges can't stand in for Guddu and Sukkur. Report: `apps/backend/experiments/reports/V1/REPORT.md`.
- **2026-12-17** (Rohail): Dashboard fixes on top of the demo MVP: Play now waits for each day to load (the map could stay on an old day while the slider ran ahead), and alerts cover every reach at the Low flood level or above, in Low, Medium and High tabs (ADR-055). `/results` is now titled "Model performance", and the PMD-FFD links are gone. Station markers no longer vanish after visiting another page.
- **2026-12-16** (Ali): Demo MVP on real data (branch `feat/demo-mvp`). The API now serves every endpoint the dashboard uses, replaying the 2022 flood season from memory (ADR-054). Forecasts are the FFC graph ridge with persistence where it doesn't beat it, tested one season at a time (ADR-053; tables `forecasts` and `forecast_skill`, migration `dc1dfe9c3a67`, applied to the dev DB; median pNSE 0.14 / 0.19 / 0.22). Risk and alerts use the FFC flood limits (ADR-055). The station panel shows each forecast's measured skill; `/results` gained the dashboard's own scores. Run with `python -m scripts.build_forecasts`, then `uvicorn app.main:app`.
- **2026-12-15** (Rohail): Planned experiment V1, virtual river stations at Taunsa, Guddu, Sukkur and Kotri from the FFC flows; piloted on 2020–2021, with 2022–2023 left for Ali to run. Handover: `docs/handovers/virtual-river-stations.md`.
- **2026-12-15** (Rohail): Frontend ready for the mid defense, on sample data (branch `feat/mid-defense-frontend`): day slider with play, station panel, satellite flood water, rain, forecast against what happened, real river shapes from `reaches`, "Not assessed" and modelled-flow styles, plus `/results` (real experiment scores) and `/sources`.
- **2026-12-15** (Rohail): FFC daily flows loaded into `ffc_daily_flows` (issue #7, ADR-051, ADR-052; migration `d41f7a9c2b60`, applied to the dev DB): 20,237 rows, 19 nodes, flood seasons 2014–2018 and 2020–2023. The daily values agree with the hand-copied annual peaks (median outflow ratio 0.99). 2012, 2013 and 2019 are still to do. Details in `docs/DATA.md`, handover in `docs/handovers/ffc-daily-flows-and-frontend.md`.
- **2026-12-15** (Hasaan): FFC annual peak flows (issue #8, ADR-050).
  - Transcribed the peak tables of the FFC 2023 and 2025 annual reports by hand. The PDF text layer is scrambled, so automatic parsing would have stored values in the wrong rows.
  - Loaded 302 rows into `ffc_annual_peaks` (migration `c67951eaea53`, applied to the dev DB): one per node and year, 19 nodes, 2010–2025, with flags. 565 values were transcribed; where both editions print a year, the copies are compared and one is kept.
  - FFC matches WAPDA within a few percent at Chashma and Jinnah.
  - GloFAS against 199 measured peaks: far too low on the Chenab, Kabul and Jhelum (median 32–59%), about right on the upper Indus (103–118%), and too high downstream and on the Ravi and Sutlej (145–412%). Details in `docs/DATA.md`.
- **2026-12-14** (Rohail): WAPDA back-fill from the "last year" columns (issue #2, ADR-048). Cleaning now adds flagged `from_last_year_column` rows for days with no sheet; real sheets win, and disagreements go to `backfill_disagreements.csv`. Code and tests only: the WAPDA load has not been re-run yet, so the coverage table above is unchanged.
- **2026-12-14** (Rohail): PMD stations linked to node catchments (issue #3, ADR-049). New table `rain_station_nodes` (migration `3039bedb302e`, applied to the dev DB) loaded with 623 links by `python -m scripts.link_pmd_stations`. 95 of 120 stations link to a node, 23 sit near a catchment edge and 8 basin tags disagree. Coordinates still to verify. Details in `docs/DATA.md`.
- **2026-12-06** (Hasaan): Satellite ingestion phase 3, Sentinel-1. 20 river reaches built from HydroRIVERS as 10 km strips in PostGIS (ADR-025, ADR-026). Water and flood area per reach and pass via Google Earth Engine with an edge-Otsu threshold (ADR-027). Loaded Jun–Oct 2022–2026: 4,245 rows in `sentinel1_reach_water`, 3,655 in `sentinel1_scenes`, no duplicates. Flood area rises in Aug–Sep and falls by Oct each year; Punjab values include rice paddies. Details in `docs/DATA.md`.
- **2026-11-27** (Hasaan): Satellite ingestion phase 1, GloFAS. v4.0 river discharge (ADR-021) at each node's matched grid cell. Loaded 91,182 rows into `glofas_discharge` (21 nodes, 2015-01-01 to 2026-11-21; consolidated to 2026-06-30, intermediate after; no flags, no duplicates). Against WAPDA (Jul–Dec 2022) it tracks Tarbela well (r 0.88) but misses the 2022 flood peaks; details in `docs/DATA.md`.
- **2026-11-26** (Hasaan): Satellite ingestion phase 2, IMERG. Daily Late V07 rainfall via NASA Harmony, averaged over each node's full catchment and local area (traced on the GloFAS river map, ADR-022). Loaded 91,266 rows into `imerg_rainfall` (21 nodes, 2015-01-01 to 2026-11-24, no flags, no duplicates). Aug 2022 local rain is highest at Sukkur and Kotri (about 10 mm/day). Downloads now retry after network errors.
- **2026-11-26** (Rohail): Loaded the PMD daily rainfall history (1981–2015) into the dev DB: 120 stations in `rain_stations` and 651,552 rows in `pmd_rainfall` (116 stations with data), with flags. Survey, rules and results in `docs/DATA.md`; ADR-023 (storage) and ADR-024 (cleaning). Command: `python -m scripts.ingest_pmd` from `apps/backend`. Station coordinates are approximate; verify them before modelling. Next steps: `docs/handovers/pmd-rainfall.md`.
- **2026-11-22** (Hasaan): Satellite and model ingestion phase 0. Seeded all 21 prototype nodes, added the geo and source-client libraries (all install on Python 3.14), and optional source credentials in settings. ADR-019 (one table per source) and ADR-020 (xarray and geo libraries). Next: GloFAS (phase 1).
- **2026-11-10** (Hasaan): Ran an independent review of the planned data sources. Added a "what each source is for" table to `docs/DATA.md` and the open findings above.
- **2026-10-18** (Hasaan): Loaded the WAPDA history into `daily_observations` on the dev DB: 7,668 rows (1,278 days × 6 stations, Jul 2022 – Oct 2026), with flags. Command: `python -m scripts.ingest_wapda` from `apps/backend`.
- **2026-10-18** (Rohail): Scaffolded the frontend in `apps/frontend`: the map dashboard with the river schematic, active alerts and reach panel (threshold staff and forecast chart). It uses sample data until the API exists. Frontend stack is ADR-010 to ADR-016, and the design system is in `apps/frontend/DESIGN.md`.
- **2026-10-18** (Hasaan): Surveyed all 54 extracted WAPDA workbooks (1,319 day sheets). Updated the quality issues and parsing rules in `docs/DATA.md`, and recorded the scope and cleaning rules as ADR-017.
- **2026-10-15**: Initialized the context docs (README, CLAUDE.md files, docs/*), `.gitignore` and `app/backend/requirements.txt`. Surveyed the WAPDA raw data: 59 workbooks, about 1,262 valid days between Jul 2022 and Oct 2026. Structure and quality issues are in `docs/DATA.md`.
- **Before 2026-10-15**: Proposal approved. WAPDA daily hydel synopsis data obtained for Jul 2022 – Oct 2026.
