# Backend (FastAPI): agent context

This is the Python service. It covers data ingestion, the digital twin state, forecasting, risk and alerts, and the HTTP API the dashboard uses.
Read the root `CLAUDE.md` first for the domain rules (units, UTC, provenance).

## Environment
- Python 3.12 or newer. The dev venv is 3.14, and all geo packages install from wheels (ADR-020). Check the ML packages before adding them.
- Dependencies live in `requirements.txt`. Pin exact versions. FastAPI is still 0.x, so a minor bump can break things.

```bash
cd apps/backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
```

<!-- Confirm these once the app is scaffolded. -->
| Task | Command |
|---|---|
| Run API | `uvicorn app.main:app --reload` (docs at `/docs`). Reads the replay window into memory at startup (ADR-054), so restart it after a data load or `build_forecasts` |
| Tests | `pytest` (fast only: `pytest -m "not integration"`) |
| Migrations | `alembic revision --autogenerate -m "<msg>"`, then `alembic upgrade head` |
| Gauge-off simulation | `python -m scripts.build_gauge_off` (after `build_forecasts`, about 75 s) writes `data/derived/gauge_off/`. Restart the API afterwards (ADR-056) |
| WAPDA load | `python -m scripts.ingest_wapda` (`--dry-run` writes only `review.csv` and `backfill_disagreements.csv` to `data/wapda/processed/`) |
| PMD rainfall | `python -m scripts.ingest_pmd` replaces `rain_stations` (from `app/ingest/pmd/rain_stations.csv`) and `pmd_rainfall`. `--dry-run` only writes `review.csv`, `impossible_day_values.csv` and `duplicate_conflicts.csv` to `data/pmd/processed/` |
| GloFAS load | `python -m scripts.ingest_glofas --start 2015-01-01 [--end YYYY-MM-DD] [--dry-run]` (needs `EWDS_API_KEY`; files are cached in `data/glofas/raw/`) |
| GloFAS cells | `python -m scripts.match_glofas_cells` (re-creates `app/ingest/glofas/node_grid_cells.csv`; review it before committing) |
| PMD station links | `python -m scripts.link_pmd_stations` replaces `rain_station_nodes` (ADR-049; needs the GloFAS flow-direction file; re-run after every `ingest_pmd`). `--dry-run` only writes `data/pmd/processed/station_links_review.csv` |
| FFC daily flows | `python -m scripts.ingest_ffc_flows <report.pdf> [--dry-run]` (the PDF must be in `data/ffc/raw/annual_reports/`; replaces that report's rows in `ffc_daily_flows`) |
| FFC annual peaks | `python -m scripts.ingest_ffc_peaks` replaces `ffc_annual_peaks` from the hand transcription `data/ffc/transcribed/annual_peaks.csv` (ADR-050). `--dry-run` only writes `data/ffc/processed/peaks_review.csv` |
| Peak comparison | `python -m scripts.compare_ffc_peaks` (after the FFC load): GloFAS and WAPDA against the FFC peaks, written to `data/ffc/processed/` |
| Catchments | `python -m scripts.build_node_catchments` (writes `data/imerg/processed/catchment_weights.csv`; run once, before the IMERG load) |
| IMERG load | `python -m scripts.ingest_imerg --start 2015-01-01 [--end YYYY-MM-DD] [--dry-run]` (needs `EARTHDATA_USERNAME`/`EARTHDATA_PASSWORD`; files are cached in `data/imerg/raw/`) |
| Reaches | `python -m scripts.build_reaches [--dry-run]` (HydroRIVERS → `reaches`; downloads to `data/hydrorivers/raw/` once; review files in `data/hydrorivers/processed/`) |
| Forecasts | `python -m scripts.build_forecasts [--dry-run]` (after the FFC load): replaces `forecasts` and `forecast_skill` with the graph ridge, tested one season at a time (ADR-053). About a minute |
| Sentinel-1 load | `python -m scripts.ingest_sentinel1 --start YYYY-MM-DD --end YYYY-MM-DD [--dry-run]` (needs `GEE_PROJECT` and `earthengine authenticate` once; run `build_reaches` first) |
| Forecast dataset | `python -m scripts.build_forecast_dataset` freezes the as-of long table to `data/derived/forecast_dataset/observations_<hash>.csv` and writes `experiments/reports/E0/dataset_manifest.json` |
| Experiments | `python -m scripts.run_experiment_e1` … `e9`, `eo1` (config in `experiments/configs/<ID>.toml`, reports in `experiments/reports/<ID>/`, forecasts in `experiments/runs/<ID>/`); `python -m scripts.update_leaderboard` rebuilds `experiments/reports/LEADERBOARD.md`. Overall results: `experiments/reports/SUMMARY.md` |
| E0 data card | `python -m scripts.run_data_audit` (reads only the frozen dataset; writes tables and figures to `experiments/reports/E0/`) |

Configuration lives in `app/core/config.py`, which reads environment variables through `pydantic-settings`.
- Put local values in `.env`, which is git-ignored. Keep `.env.example` committed and up to date.
- `DATABASE_URL` must use the `postgresql+asyncpg://` scheme.

## Layout
The code is organised by domain. Folders marked *(planned)* don't exist yet.
```
app/
  main.py          FastAPI app, startup load of the replay window, router registration
  core/            settings, async DB engine/session
  models/          SQLAlchemy tables: Node, DailyObservation, FfcDailyFlow, GlofasDischarge, ImergRainfall,
                   RainStation, PmdRainfall (PMD gauges are stations, not nodes; ADR-023),
                   RainStationNode (which nodes each station's rain drains to; ADR-049),
                   FfcAnnualPeak (yearly peak flow per node, from FFC annual reports; ADR-050),
                   Reach, Sentinel1Scene, Sentinel1ReachWater (PostGIS geometry; ADR-026),
                   Forecast, ForecastSkill (ADR-053)
  routes/          API routers (network, state, series, risk, water), schemas.py, dependencies.py
  ingest/wapda/    station_aliases → sheet_finder → sheet_parser → cleaning → load_to_db
  ingest/glofas/   request_builder → file_downloader → grid_reader → cleaning → load_to_db
                   (grid_cell_matcher + node_grid_cells.csv: each node's grid cell)
  ingest/imerg/    request_builder → file_downloader → catchment_averager → cleaning → load_to_db
                   (catchment_builder: each node's catchment and local area, as IMERG cell weights)
  ingest/pmd/      station_names (+ rain_stations.csv: station catalog with approx. coordinates and basin)
                   → sheet_parser → cleaning → load_to_db
                   station_linker (stations → node catchments, ADR-049)
  ingest/hydrorivers/ reach_builder (+ reach_edges.csv: the node pairs) → load_to_db (ADR-025)
  ingest/sentinel1/ earth_engine_reader (the only Earth Engine caller) → pass_grouper → water_threshold
                   → cleaning → load_to_db (ADR-027)
  ingest/ffc/      site_names → peaks_reader (hand transcription of the annual-report peak tables)
                   → cleaning → load_to_db (ADR-050)
                   daily flows: daily_flow_parser → daily_flow_cleaning → load_daily_flows (ADR-051, ADR-052)
  ingest/<source>/ one package per further source (planned)
  twin/            replay_clock (what is known when), usable_values, node_readings, river_network,
                   replay_store (the replay window held in memory; ADR-054)
  forecast/        demo path: graph_ridge (model + honest test), reference_tables, load_to_db, forecast_reader (ADR-053)
                   experiment path: long_table (all sources, with available_at) → asof_window (inputs/targets +
                   leakage checks) → normalisation → dataset_freeze; data_audit (E0 checks); models and evaluation
                   reference/ (committed CSVs: FFC thresholds, node types, river edges, data availability)
  risk/            categories, assessment (reasons, alerts; ADR-055)
alembic/           migrations
scripts/           CLI jobs, e.g. ingest_wapda.py, ingest_glofas.py, ingest_imerg.py
experiments/       configs/ (TOML), reports/<id>/ (committed), runs/ (git-ignored). Plan: docs/EXPERIMENTS_PLAN.md
tests/
```
The API never imports `ingest`. Only scripts (and a scheduler, later) call it.

## Conventions
- **Models and schemas:**
  - Use SQLAlchemy 2.x typed models (`Mapped[...]`).
  - Keep API shapes in Pydantic v2 schemas, separate from the models.
- **Schema changes:** every schema change goes through an Alembic migration. Never change tables by hand.
- **Async database (ADR-009):** the DB layer is async, using SQLAlchemy `AsyncSession` and the asyncpg driver. The engine, `SessionLocal`, `Base` and `get_db` live in `app/core/database.py`.
  - `await` every DB call (`await session.execute(...)`, `await session.commit()`).
  - Never rely on lazy loading. Load related rows up front with `selectinload(...)`, or you'll get a `MissingGreenlet` error.
  - Routes that touch the DB are `async def` and get their session from `Depends(get_db)`.
  - Never call blocking code inside `async def`, e.g. `requests`, `time.sleep` or heavy pandas/model work. Use `httpx.AsyncClient` for downloads.
  - CPU-heavy work, such as raster processing, model training or GNN inference, runs in separate scripts or worker processes, not inside request handlers.
  - Async tests use `@pytest.mark.anyio`.
- **Data handling uses pandas.** Parsing, cleaning and reshaping work on DataFrames, the same way for every source, so the pipelines look alike. Prefer column operations and boolean masks over loops through rows.
  - Gridded and raster data (NetCDF, GeoTIFF) is read with xarray or rioxarray and turned into a DataFrame at the module boundary, e.g. one row per node per day (ADR-020). Everything after that is pandas.
- **One table per satellite or model source** (ADR-019), e.g. `glofas_discharge`, `imerg_rainfall`. `daily_observations` is the WAPDA gauge table.
- **Credentials** for data sources (`EWDS_API_KEY`, `EARTHDATA_USERNAME`, `EARTHDATA_PASSWORD`, `GEE_PROJECT`) are optional settings in `app/core/config.py`. They are read from `.env` and never committed. Earth Engine's login itself is stored by `earthengine authenticate` in the user folder.
- **Geometry (ADR-026):** PostGIS through GeoAlchemy2 (`Geometry(..., srid=4326)`). Write with `geoalchemy2.shape.from_shape`, read with `to_shape`. `alembic/env.py` uses GeoAlchemy2's helpers so autogenerate ignores PostGIS's own tables.
- **Collectors:**
  - Each collector is idempotent: fetch raw data, store it untouched, parse, validate, then upsert. Re-running it for the same date must not create duplicates.
  - Validation flags bad values and does not silently drop them. Record why a row was rejected.
- **Naming:** units go in names (`inflow_cfs`, `level_ft`, `storage_maf`). Station and node IDs are stable lowercase slugs (`tarbela`, `ghazi_barotha`).
- **File names:** a module's name says what it does, e.g. `sheet_finder.py`, `sheet_parser.py`, `load_to_db.py`. Avoid vague names such as `utils.py`, `helpers.py`, `common.py`, `misc.py`, or single generic words like `files.py` and `load.py`.
- **API:**
  - Set the router tags and operation ids to clean names, because the frontend generates its typed client from `/openapi.json`.
  - Every response that carries a value also carries its timestamp, so the UI can show how fresh it is.
- **Tests:** see the Tests section below.

## Tests
Tests use pytest and live in `tests/`, beside `app/`, not inside it. **The `tests/` tree mirrors `app/`**, so the tests for any module are easy to find.
```
tests/
  conftest.py            shared setup (test DB session, API client)
  fixtures/              small real sample files (e.g. a few WAPDA sheets)
  core/                  tests for app/core/
  models/                tests for app/models/
  routes/                tests for app/routes/   (API tests)
  ingest/wapda/          tests for app/ingest/wapda/
  ...                    one folder per app/ module, added as modules appear
```
- **Naming:** test files are named `test_<thing>.py`, e.g. `tests/ingest/wapda/test_parser.py` tests `app/ingest/wapda/parser.py`. One test function checks one behaviour, and its name says what that behaviour is (`test_skips_stale_template_sheets`).
- **Fast vs slow tests:**
  - Unit tests are fast and use no database or network. Write these by default.
  - Tests that need the database are marked `@pytest.mark.integration`. Run only the fast ones with `pytest -m "not integration"`.
- **API tests** use httpx `ASGITransport` against the FastAPI app, with dependencies swapped through `app.dependency_overrides`.
- **Fixtures:** files in `tests/fixtures/` are small extracts of real raw data. Never point tests at the full files in `data/`.

## Data parsing gotchas
Before touching `ingest/wapda`, read the WAPDA section of `docs/DATA.md`. In short:
- Parse only the per-day sheets (`1`…`31` and `Synopsis`). Ignore `Summary`, `Monthly`, `Comparison`, `Peak` and `Sheet1–5`.
- Find station rows by name, not by fixed row number. At least one sheet is shifted down by one row.
- The expected date is the filename month plus the sheet day. Cross-check it against the `DATA FOR:` cell, and flag mismatches because they are usually stale copies.
- Range-check every value. The files contain manual typos such as `121.3` for `1213` and `120.4.95`, as well as `#REF!` errors.
