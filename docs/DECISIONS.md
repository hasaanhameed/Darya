# Decisions

This is a log of significant technical decisions, kept as lightweight ADRs.

**How to use it**
- One entry per decision. Number entries in sequence and never reuse a number.
- Never delete an entry. When a decision changes, add a new entry and mark the old one `Superseded by ADR-xxx`.
- Status is one of `Proposed`, `Accepted`, `Superseded` or `Deprecated`.
- Proposed items move to Accepted once the team agrees.

**Template**
```
## ADR-XXX: <title>
- Date: YYYY-MM-DD
- Status: Proposed | Accepted | Superseded by ADR-YYY
- Context: why this needed deciding
- Decision: what we will do
- Consequences: what gets easier / harder
```

---

## ADR-001: FastAPI for the backend
- Date: 2026-10-15
- Status: Accepted
- Context: The data pipeline, satellite processing and ML are all in Python. We want one language from raw data through to the API.
- Decision: The backend is a Python FastAPI service in `app/backend`.
- Consequences: We get automatic OpenAPI output, which the frontend uses to generate a typed client. FastAPI is still 0.x, so versions must be pinned exactly.

## ADR-002: Next.js for the frontend
- Date: 2026-10-15
- Status: Accepted
- Context: The dashboard needs an interactive map, charts and a time slider. Next.js is a current framework with good map support.
- Decision: The dashboard is built with Next.js (App Router) in `app/frontend`.
- Consequences: Map libraries must be loaded on the client only, with no server-side rendering. The frontend reaches data only through the FastAPI API.

## ADR-003: PostgreSQL as the database
- Date: 2026-10-15
- Status: Accepted
- Context: The twin needs relational data (nodes, reaches, forecasts), time series and, later, spatial queries.
- Decision: Use PostgreSQL. Schema changes are made with Alembic migrations. Use the psycopg 3 driver. *(The driver is superseded by ADR-009, which uses asyncpg.)*
- Consequences: Plain tables with `(node_id, observed_at)` indexes are enough at our scale. PostGIS and TimescaleDB can be added later without changing databases.

## ADR-004: Monorepo layout
- Date: 2026-10-15
- Status: Accepted
- Decision: One repository with `app/backend`, `app/frontend`, `docs` and `data` (git-ignored).
- Consequences: Docs and code change together in the same PR. Agent context lives in `CLAUDE.md` (root and backend) and `app/frontend/DESIGN.md`.

## ADR-005: Raw data stays out of git
- Date: 2026-10-15
- Status: Accepted
- Context: Raw data will grow large once satellite imagery arrives. Some of it, such as the WAPDA files, was obtained on request.
- Decision: `data/` and the proposal PDF are git-ignored and shared through the team drive. `docs/DATA.md` documents what goes where.
- Consequences: A fresh clone has no data, and setup must say where to get it. Raw files are never edited.

## ADR-006: pip + requirements.txt for the backend
- Date: 2026-10-15
- Status: Accepted
- Decision: Use a plain `venv` and pinned `app/backend/requirements.txt`. Add geo and ML packages only when their ADRs are accepted.
- Consequences: The setup is simple and familiar. Lockfile and dependency-group features (e.g. uv) are not used for now.

## ADR-007: Supabase as hosted PostgreSQL for development
- Date: 2026-10-16
- Status: Accepted
- Context: The team needs a shared PostgreSQL database without having to run a server.
- Decision: Use a Supabase project (`darya-dev-db`, Mumbai region, free tier) **as plain PostgreSQL only**.
  - The Data API is off and GitHub integration is not used.
  - The backend connects through the Session pooler string kept in `.env`.
  - Schema changes still go through Alembic.
- Consequences:
  - There is no database to host ourselves, and PostGIS is available as an extension.
  - The free tier has a 500 MB limit and pauses after about a week of inactivity.
  - We can move to any other PostgreSQL later, because nothing depends on Supabase-specific features.

## ADR-008: Backend tests mirror the app layout
- Date: 2026-10-16
- Status: Accepted
- Decision:
  - `tests/` sits beside `app/` and mirrors its folders (`tests/ingest/wapda/` tests `app/ingest/wapda/`).
  - Tests that need the database are tagged with the pytest marker `integration`, so we don't need separate `unit/` and `integration/` folders.
  - `alembic/` and `alembic.ini` also sit beside `app/`.
- Consequences: Tests for any module are easy to find, and fast tests run with `pytest -m "not integration"`. The details are in `apps/backend/CLAUDE.md`.

## ADR-009: Async database layer with asyncpg
- Date: 2026-10-16
- Status: Accepted
- Context:
  - Darya is meant to **grow past a demo** into a system agencies can rely on.
  - Most of its runtime work is waiting on I/O: downloading from several sources, writing to the twin, and serving many dashboard users during a flood.
  - In real use, large updates can arrive from several sources at once, and the twin should reflect them as soon as possible.
  - Moving from sync to async later would mean rewriting every DB call, route and test. Choosing now, while the codebase is empty, costs almost nothing.
- Decision:
  - The backend uses async SQLAlchemy (`AsyncSession`), `async def` routes, and `httpx.AsyncClient` in collectors.
  - The driver is **asyncpg**. psycopg's async mode doesn't work with Windows' default event loop, and asyncpg works everywhere with no extra setup.
  - CPU-heavy work (forecasting, GNN, raster processing) still runs in separate worker processes. Async doesn't speed it up.
- Consequences:
  - Collectors can fetch from many sources in parallel, and the API handles high traffic efficiently.
  - Code is a bit stricter: every DB call needs `await`, related rows must be loaded up front, and tests need anyio. These rules are in `apps/backend/CLAUDE.md`.
  - Scaling beyond one process means adding more workers, and the database's connection limit becomes the next ceiling.

## ADR-010: MapLibre GL with an OpenFreeMap basemap
- Date: 2026-10-18
- Status: Accepted (resolves P-4)
- Context: The map is the main screen. River reaches must be colored by risk and stand out against a quiet basemap. The time slider redraws the map often, and a satellite water layer comes later.
- Decision: Use MapLibre GL through `react-map-gl`, with an OpenFreeMap vector basemap restyled to be muted.
- Consequences:
  - Free, with no API key. Reach colors come straight from data, and the basemap can be toned down as much as we want.
  - It renders with WebGL, so the component is client-only (`next/dynamic` with `ssr: false`, per ADR-002).
  - It's harder to learn than Leaflet. deck.gl can be added later if layers get heavy.

## ADR-011: Tailwind 4 with shadcn/ui, restyled
- Date: 2026-10-18
- Status: Accepted (resolves P-9, styling)
- Context: We need accessible controls (slider, select, tabs, dialog) without a heavy UI kit or its recognisable default look.
- Decision: Style with Tailwind 4 using our own design tokens. Add shadcn/ui components one at a time, only when a screen needs them, and restyle each to our tokens.
- Consequences:
  - The components are copied into our repo, so we own and can change them. Keyboard support comes from Radix underneath.
  - shadcn's default look and its Lucide icons must not ship (see `apps/frontend/DESIGN.md` and ADR-015).

## ADR-012: TanStack Query, with the generated API client added later
- Date: 2026-10-18
- Status: Accepted (resolves P-9, data fetching)
- Context: The time slider and map request data often, so caching and loading states matter. The backend has no endpoints yet.
- Decision: Use TanStack Query for all API calls. For now, use hand-written types and a small fetch layer in `src/lib/api/`. Once the backend publishes `/openapi.json`, replace them with a client generated by `@hey-api/openapi-ts`.
- Consequences:
  - Caching, retries and loading states come built in.
  - The hand-written types must be kept close to what the backend builds until the generated client replaces them.

## ADR-013: Recharts for charts
- Date: 2026-10-18
- Status: Accepted
- Context: The reach panel needs a time-series chart of observed values, a forecast line and an uncertainty band.
- Decision: Use Recharts. Draw the band as a range area (low to high), and the forecast as a dashed line.
- Consequences: It's widely documented and easy for all three of us. Its default styling is recognisable, so every chart is restyled to our tokens.

## ADR-014: IBM Plex Sans as the UI font
- Date: 2026-10-18
- Status: Accepted
- Context: `apps/frontend/DESIGN.md` bans Inter, Geist and Space Grotesk. The dashboard needs a font that is clear at small sizes and has tabular figures, so numbers line up.
- Decision: Use IBM Plex Sans, loaded with `next/font/google`. Numbers use `font-variant-numeric: tabular-nums`.
- Consequences: The font is free and self-hosted by Next.js at build time. If an Urdu interface is added later, it needs a separate Urdu font.

## ADR-015: Phosphor icons, plus custom map markers
- Date: 2026-10-18
- Status: Accepted
- Context: `apps/frontend/DESIGN.md` says not to use the default Lucide set as-is, and to choose icons deliberately.
- Decision: Use `@phosphor-icons/react` for UI icons, in the Regular weight only. Map markers for node types (dam, barrage, headworks, gauge, confluence) are simple custom shapes. Replace the Lucide imports that shadcn components bring in with Phosphor.
- Consequences: Icons look consistent and aren't the default. Icons are only used where they help recognition, not as decoration.

## ADR-016: npm, with Vitest and Testing Library for frontend tests
- Date: 2026-10-18
- Status: Accepted
- Decision:
  - Use npm, which comes with Node, with a committed `package-lock.json`. Pin exact versions.
  - Use Vitest with React Testing Library for unit tests. Start with the logic that must be right: unit and time formatting (UTC to PKT) and risk-category mapping.
  - Browser end-to-end tests (e.g. Playwright) are left for later, when the pages are stable.
- Consequences: Nothing extra to install, which matches the backend's plain pip setup (ADR-006). There are no browser tests yet.

## ADR-017: WAPDA data scope and cleaning rules
- Date: 2026-10-18
- Status: Accepted
- Context:
  - A full survey of the 54 WAPDA workbooks (1,319 day sheets) found under 1% typo values, 41 stale copied sheets, and sheets copied from months that have no file of their own. Details are in `docs/DATA.md`.
  - WAPDA data is historical, not live. It serves as ground truth for training and evaluating forecasts, so bad values directly distort scores.
- Decision:
  - **Gomal Zam is dropped.** It isn't on the river graph, and it is the noisiest station (most typos, a repeated placeholder level, some flows converted from m³/s). WAPDA ingestion covers 6 stations: Tarbela, Ghazi Barotha, Mangla, Warsak, Chashma and Jinnah. T-4 EXT is read only to check Tarbela's total outflow.
  - **Typos are flagged, never corrected.** A value far from its neighbouring days is kept as written and marked `suspect`. Training and evaluation ignore suspect values.
  - **Stale copies are skipped.** A sheet identical to the sheet for the date it claims is not stored.
  - **Copied sheets from months with no file use the sheet's own date.** If a sheet's `DATA FOR:` date is about a month or more earlier and no real sheet exists for that date, its data is stored under that date and marked `date_from_sheet`.
  - **Date typos use the expected date.** If the claimed date has its own sheet with different data, the date cell is treated as the typo (all 4 cases are one day off).
- Consequences:
  - The prototype loses Gomal Zam. It can be added back later from the same files if needed.
  - Every stored value can be traced to its file and sheet, and every change in how a value was read is visible through its flag.
  - The rules need a short manual review of the flagged rows before the first load.

## ADR-018: Shared daily observation tables
- Date: 2026-10-18
- Status: Accepted. Narrowed by ADR-019: `daily_observations` now holds gauge data (WAPDA), and satellite and model sources get their own tables.
- Context: Several sources (WAPDA now; FFC, IRSA, GloFAS and others later) report daily values for the same river points. One table per source would make every comparison and every API query join several tables.
- Decision:
  - `nodes` holds the river points (slug id, name, river, approximate location). It is seeded with the 6 WAPDA stations.
  - `daily_observations` holds one row per node, per day, per source, with a `source` column. The unique key is `(node_id, observed_on, source)`, so different sources for the same day sit side by side.
  - Its value columns follow the WAPDA structure for now (level, inflow, turbine, other and total outflow, irrigation indent) and are extended by migration when another source needs more.
  - Values keep their native units. Each row carries `flags`, `source_file`, `sheet` and `ingested_at`.
  - A source's loader replaces only its own rows (delete by `source`, then insert), so re-running a load is safe and never touches other sources.
- Consequences: One query covers all sources. The WAPDA-shaped columns will need changes once a source with different variables (e.g. discharge in m³/s, rainfall) arrives.

## ADR-019: One table per satellite and model source
- Date: 2026-11-22
- Status: Accepted. Followed for PMD station rainfall too (ADR-023: `rain_stations` and `pmd_rainfall`).
- Context:
  - GloFAS (modelled discharge in m³/s), IMERG (catchment rainfall in mm) and Sentinel-1 (water extent per image) have different variables, units and provenance (product version, run, scene).
  - Fitting them into the WAPDA-shaped `daily_observations` would mean many mostly empty columns.
- Decision:
  - Each new source gets its own table, shaped for that source: `glofas_discharge`, `imerg_rainfall`, `sentinel1_scenes` and `sentinel1_reach_water` (per reach and pass, ADR-027).
  - All tables still key on `node_id` (or reach) and `observed_on`, keep native units in column names, and carry `flags`, `source_file` and `ingested_at`.
  - `daily_observations` stays as the WAPDA table.
  - All 21 prototype nodes are seeded in `nodes`, so gridded sources can cover the whole network.
- Consequences:
  - Each table is easy to read and to load on its own.
  - Model inputs and API queries join several tables. We revisit this choice (for example a shared long-format table or a view) when training starts.

## ADR-020: xarray and geo libraries for gridded data
- Date: 2026-11-22
- Status: Accepted (resolves P-3)
- Context: GloFAS and IMERG come as NetCDF grids, Sentinel-1 as Cloud-Optimised GeoTIFFs, and catchments and reaches are polygons. pandas alone can't read these.
- Decision:
  - **Reading:**
    - xarray reads grids, through the netCDF4 engine;
    - rasterio and rioxarray read rasters;
    - geopandas reads polygons;
    - pyflwdir traces catchments on flow-direction grids (ADR-022).
  - **Clients:** `cdsapi` (GloFAS), `harmony-py` (IMERG), and `earthengine-api` (Sentinel-1, ADR-027).
  - **Gridded data becomes a pandas DataFrame at the module boundary** (e.g. one row per node per day). Cleaning and loading stay in pandas, as for WAPDA.
  - All of these install from wheels on the dev venv (Python 3.14, GDAL 3.12 bundled with rasterio), so no system GDAL is needed.
- Consequences:
  - The pipelines look alike after the first step, whatever the source format.
  - The dependency list grows. Versions are pinned in `requirements.txt`.

## ADR-021: GloFAS v4.0 reanalysis as modelled river flow
- Date: 2026-11-22
- Status: Accepted (resolves P-7)
- Context:
  - Measured history (WAPDA) starts in Jul 2022, and models need data from 2015.
  - GloFAS v5.0 was released in Jul 2026, but only as consolidated data (no daily updates), with no published upstream-area file. Live GloFAS forecasts are still v4.
- Decision:
  - **Version and products:** v4.0 reanalysis from EWDS, from 2015-01-01:
    - `consolidated` up to 2026-06-30;
    - `intermediate` after that, about 4 days behind.
  - **Never mix versions.** The version is stored on every row and is part of the unique key.
  - **One cell per node:** the nearest main-river cell, chosen by the rule in `docs/DATA.md`. Two cells are chosen by hand (Panjnad, Rasul). The matches are committed as `node_grid_cells.csv`.
  - **The day** is the UTC day the 24-hour mean covers (the value's 00 UTC stamp minus one day).
- Consequences:
  - We get a consistent daily flow series for all 21 nodes from 2015, for training and live use.
  - **Moving to v5** means re-matching the cells and doing a full reload. Plan it once v5 forecasts and v5 intermediate data are both available (expected Dec 2026 or later).

## ADR-022: IMERG Late rainfall averaged over catchments traced on GloFAS's river map
- Date: 2026-11-26
- Status: Accepted
- Context:
  - Rain over each node's catchment (the land that drains into it) is a main forecast input.
  - **IMERG choice:** IMERG Final stopped at 2025-09-30 while its V08 is prepared, and the Late run (~14 h delay) is what a live system would use.
  - **Catchment choice:** catchment outlines could come from HydroBASINS polygons or from GloFAS's own flow-direction (LDD) grid. An independent review compared the two and recommended GloFAS.
- Decision:
  - **Rainfall product:** IMERG daily **Late** V07 (`GPM_3IMERGDL`), for both training and live use. Fetched through NASA Harmony, cut to our area and to the `precipitation` variable only.
  - **Catchment map:** catchments are traced upstream from each node's GloFAS cell (`node_grid_cells.csv`) on the **GloFAS v4.0 LDD grid**, with `pyflwdir`. HydroBASINS is not used.
- Consequences:
  - Rain and flow describe the same water. GloFAS's quirks, such as the Chenab joining the Jhelum at Rasul, appear the same way in both.
  - The tracing checks itself: a catchment's area must match GloFAS's upstream area at the node's cell.
  - Outlines are on a 5 km grid. That is finer than IMERG's 10 km and changes catchment averages by about 1% at our catchment sizes (24,000–830,000 km²).
  - Flat irrigated plains drain on the map to whichever river they reach, and canals aren't represented. Rain there adds little to river flow, so the model has to learn that.
  - Record version labels change within V07 (V07B, V07C). V08 means re-downloading and reloading everything.

## ADR-023: PMD station rainfall in its own tables, with a station catalog
- Date: 2026-11-26
- Status: Accepted
- Context:
  - PMD gave us daily rain-gauge totals for 120 stations (122 names as written), 1981–2015, in one workbook. It is the only measured rainfall from before IMERG (2000), so it gives models a long rain → flow history. It is loaded once, like WAPDA.
  - Rain gauges are weather stations, not points on the river network. The file has no coordinates or basin.
  - Two options: add the stations to `nodes` with a `rainfall_mm` column in `daily_observations`, or give them their own tables (as ADR-019 does for each new source).
- Decision:
  - **Two new tables:**
    - `rain_stations` (slug id, name, PMD name as written, approximate lat/lon, province, basin);
    - `pmd_rainfall` (one row per station per day: `rainfall_mm`, `rainfall_raw` as written, `flags`, `source_file`, `sheet_row`, `ingested_at`; unique on station and day).
  - **All stations are loaded,** each tagged `basin` = `indus` or `outside`, so models can filter later instead of us deciding now.
  - **Station coordinates come from a committed catalog,** `app/ingest/pmd/rain_stations.csv`, compiled from public sources and marked approximate *(to verify)*. The loader replaces `rain_stations` from it on every run.
  - **Linking stations to river nodes is deferred.** It will use the node catchments from ADR-022, so `rain_stations` has no `node_id` yet.
- Consequences:
  - `nodes` stays a river graph, and `daily_observations` keeps its WAPDA shape.
  - Fixing a coordinate means editing the CSV and re-running the load.
  - Model inputs will need a station → catchment join once it is built.

## ADR-024: PMD rainfall cleaning rules
- Date: 2026-11-26
- Status: Accepted
- Context: The survey (`docs/DATA.md`, "PMD: daily station rainfall") found "no reading" markers, garbled cells, values on dates that don't exist, negatives, 153 duplicate station-months, a few extreme values (some real, some not) and two stations whose values look modelled.
- Decision (flag, never correct, as in ADR-017):
  - **Blank cells are missing, not zero,** and produce no row. Days that don't exist (30 Feb…) are not stored, but they are counted and listed in the review file.
  - **Markers and garbled text** (`----`, `*`, `***` on a real day, `.0   1`) are stored with an empty value and flagged `missing_marker` or `not_numeric`.
  - **Negative values** are kept as written and flagged `suspect_negative` (they may be a trace code).
  - **A station-month with a non-zero value on a day that doesn't exist** has all its rows flagged `month_has_impossible_day`, because its days may be shifted.
  - **Duplicate station-months:** identical copies become one row. For copies that differ, the first one (lowest sheet row) is kept and flagged `duplicate_conflict`.
  - **Garhi Dopatta and Kotli** are loaded with `not_gauge_precision` on every row.
  - **More than 300 mm in a day** is flagged `extreme_rainfall`, but **not** excluded, because some are real (Islamabad 591.9 mm on 24 Jul 2001).
  - All flags except `extreme_rainfall` mean "exclude from training and scoring".
- Consequences:
  - Every stored value is exactly as written and can be traced to its Excel row.
  - `extreme_rainfall` rows need a short manual check before training.
  - If PMD confirms the trace codes (`-1`, `0.01`) or the shifted months, the rules change here and the data is reloaded.

## ADR-025: A reach is a strip along the river between two nodes
- Date: 2026-12-05
- Status: Accepted
- Context: Sentinel-1 measures water over an area, but the network so far is only points (nodes). The twin's basic unit is the reach (`docs/ARCHITECTURE.md`), so each reach needs a shape.
- Decision:
  - A reach runs between two consecutive nodes on the river graph (upstream → downstream).
  - Its shape is the river line between the two nodes, taken from HydroRIVERS, widened by **10 km on each side** (wide enough for the Indus floodplain in Sindh).
  - Where a tributary joins a bigger river before reaching its downstream node (e.g. the Kabul at Attock), its reach stops at the confluence. The shared stretch belongs to the main river's reach, so no stretch is counted twice. Strips are also trimmed where they overlap at junctions.
  - The node pairs are listed in `app/ingest/hydrorivers/reach_edges.csv`. Reaches get stable slugs, e.g. `chashma_taunsa`.
- Consequences:
  - Water and flooded area are measured along the river, which matches how the twin and the map talk about reaches.
  - It needs HydroRIVERS once, plus a hand check of each reach, because the river line must connect the two nodes.
  - A box around each node was simpler but measures water near a point, not along a reach.

## ADR-026: PostGIS for geometry
- Date: 2026-12-05
- Status: Accepted (resolves P-1)
- Context: Reach shapes (ADR-025) and Sentinel-1 scene footprints are geometry. They could live in files and text columns, or in the database as real geometry.
- Decision:
  - Turn on the PostGIS extension through an Alembic migration (Supabase supports it).
  - Store reach shapes and scene footprints as PostGIS `geometry` columns in WGS84 (EPSG:4326).
  - Use GeoAlchemy2 for the SQLAlchemy column types.
- Consequences:
  - The database can answer spatial questions directly (which reaches a scene covers, map tiles later with `ST_AsMVT`).
  - It adds GeoAlchemy2 as a dependency, and every database the project runs on needs the PostGIS extension.

## ADR-027: Google Earth Engine for Sentinel-1 water per reach
- Date: 2026-12-05
- Status: Accepted (resolves P-8)
- Context:
  - Planetary Computer's terrain-corrected `sentinel-1-rtc` needs an approved account, and has had no new images since 2026-11-25 (GitHub issue microsoft/PlanetaryComputer#521).
  - Copernicus Data Space (openEO) is current but has a monthly processing quota, queued jobs and the most complex code.
- Decision:
  - Use Earth Engine's `COPERNICUS/S1_GRD` (IW mode, VV, dB), with a Google Cloud project registered for noncommercial use (Community tier, 150 EECU-hours a month). The project id is `GEE_PROJECT` in `.env`; the login is stored by `earthengine authenticate`, outside the repo.
  - All images from one satellite on the same UTC day and relative orbit form one **pass**, mosaicked into one picture.
  - For each reach and pass, Earth Engine returns a histogram of VV at 40 m pixels after a 3×3 median filter, counting only pixels **within 300 m of the normal river's edge** (JRC), where water and land are balanced ("edge Otsu"). The water threshold is found with Otsu's method in our code.
  - It falls back to **−16 dB** when Otsu lands outside −24…−13 dB or there are too few edge pixels. In Aug 2022 monsoon images, water peaks near −20 dB and land near −9 dB with the dip at −16 to −15 dB; a fixed −18 dB missed about a fifth of the normal river, and Otsu over the whole strip often split wet from dry land instead (the developer chose edge Otsu on 2026-12-05).
  - Permanent water is JRC Global Surface Water `seasonality` ≥ 10 months (GEE copy). Flood area = water outside permanent water.
  - We store numbers per reach and pass (areas in km², threshold in dB), not water-mask images. Masks can be exported later when the map needs them.
- Consequences:
  - Current images and no large downloads. The image processing runs on Google's servers, so only our part (threshold, flags, loading) is unit-tested.
  - The images are not corrected for brightness on slopes, which matters in the mountains but hardly on the flood plains.
  - We depend on Google's terms and quota, which changed in 2026.
## ADR-028: PyTorch and PyTorch Geometric for neural forecasting models
- Date: 2026-12-06
- Status: Accepted (resolves P-2; plan decision D1 in `docs/EXPERIMENTS_PLAN.md`)
- Context: The experiment plan needs LSTMs (E2) and graph models (E3, E8). The graph has 21 nodes.
- Decision: Use PyTorch, with PyTorch Geometric for the graph layers. Install them when E2 starts, not before, after checking that both install on Python 3.14.
- Consequences:
  - Most graph-forecasting papers and their code use this stack, so their layers can be reused instead of written by hand.
  - Both run on CPU at this graph size, so no GPU is needed for E2 and E3.
  - E0 and E1 need neither library.

## ADR-029: MLflow, run locally, for experiment tracking
- Date: 2026-12-06
- Status: Accepted (plan decision D2)
- Context: Later experiments produce many runs that need comparing. Weights & Biases needs an account and uploads results to its cloud. CSV files alone make comparing runs slow.
- Decision:
  - Track model runs with MLflow, stored locally in `apps/backend/experiments/runs/` (git-ignored) and browsed with `mlflow ui`.
  - Install it in E1, when the first model runs start. E0 trains no models; it records the git commit, config, dataset hash and run time in a manifest file.
  - Every experiment also writes a plain `REPORT.md` with figures, so results can be read without MLflow.
- Consequences: The tool is free and needs no account, and no data leaves the machine. Runs live on one laptop unless the folder is shared.

## ADR-030: Layout for forecasting code, configs and experiment reports
- Date: 2026-12-06
- Status: Accepted (plan decision D3)
- Decision:
  - **Code:** reusable code goes in `apps/backend/app/forecast/` (the module `apps/backend/CLAUDE.md` already plans), for example dataset building, the river graph, metrics and, later, models. The API will serve the chosen model from there.
  - **Reference tables:** small tables (FFC thresholds, node types, river edges, data availability) are committed CSVs in `app/forecast/reference/`, like `node_grid_cells.csv`.
  - **Scripts:** command-line jobs go in `apps/backend/scripts/`.
  - **Configs:** experiment configs go in `apps/backend/experiments/configs/` as TOML, which Python reads with no extra library.
  - **Reports:** reports and figures go in `apps/backend/experiments/reports/<id>/` and are committed.
  - **Run outputs:** run outputs and checkpoints go in `apps/backend/experiments/runs/`, which is git-ignored.
  - **Derived data:** frozen datasets go in `data/derived/forecast_dataset/`, which is git-ignored like all of `data/`.
- Consequences: Research code and production code are the same code. Reports travel with the repo, and large outputs stay out of it.

## ADR-031: Forecast issue time and lead days
- Date: 2026-12-06
- Status: Accepted (plan decision D4)
- Context:
  - The plan assumed day *d*'s WAPDA value is known on day *d*.
  - Each WAPDA sheet is normally issued the day after its reporting day (`docs/DATA.md`, cell `B46`).
- Decision:
  - A forecast is issued at **08:00 PKT (03:00 UTC) on day T**.
  - It may use only values that `app/forecast/reference/data_availability.csv` says are available by then. For WAPDA, that means reporting days up to T−1.
  - **Leads 1, 2 and 3 are days T, T+1 and T+2:** the next three daily values not yet reported.
- Consequences:
  - Lead 1 is a real forecast: day T's value is first reported on T+1.
  - Persistence means "the last reported value", which is day T−1.
  - The exact WAPDA release hour is unconfirmed. If it turns out to be later than 08:00 PKT, the availability table changes and the dataset is rebuilt.

## ADR-032: Forecast targets: total outflow, plus inflow at Tarbela and Mangla
- Date: 2026-12-06
- Status: Accepted (plan decision D5)
- Context:
  - FFC flood categories are defined on outflow.
  - At Tarbela and Mangla, though, outflow is mostly an operator's release decision, while inflow is the natural flood signal.
- Decision:
  - The main target at every node is daily **total outflow** in cusecs (`outflow_cfs`; WAPDA column U, the figure `docs/DATA.md` says to trust).
  - Tarbela and Mangla also have **inflow** (`inflow_cfs`) as a second target.
  - Level stays an input only.
- Consequences:
  - Flood categories come straight from the forecast outflow.
  - The two dams get a hydrological target that doesn't depend on release decisions.
  - Scores are reported per target, so there are two rows for those two dams.
  - **Exception found in E0:** Ghazi Barotha's WAPDA flows are the power-channel flow, not river flow, so it is not scored. It can still be an input.

## ADR-033: Training and test years while measured history starts in 2022
- Date: 2026-12-06
- Status: Accepted (plan decision D6)
- Context:
  - The plan's default is to train on years up to 2021 and test on 2022 and 2025.
  - Measured flows (WAPDA) start in **Jul 2022** and cover only 6 of the 21 nodes. The back-fill from the "last year" columns would add Jul 2021 – Jun 2022, but it isn't built and needs the raw files.
  - GloFAS covers 2015 onward but misses flood peaks (`docs/DATA.md`).
- Decision:
  - **For now: leave-one-season-out cross-validation over the measured years.**
    - To score 2022, models train on the other measured years; the same goes for 2025.
    - Every input still obeys the as-of rule (ADR-031).
    - Training sees years *after* the test year, so reports call this "cross-validation", never "operational hindcast".
    - Model selection happens inside the training years only, never on 2022 or 2025.
  - **GloFAS is an input, never a target.** Models are scored only against measured flows.
  - **Only nodes with measured flows are scored:** for now, the 6 WAPDA nodes. The other 15 join when FFC, FFD or the historical-records request gives measured data.
  - **When measured history from 2015 arrives,** switch to the plan's default: frozen training up to 2021, plus the operational-update run.
- Consequences:
  - Results can be produced now, but they are an optimistic upper bound of what a real deployment would get, because training includes later years.
  - With about 4 measured monsoons, every score has wide intervals. The significance rules in the plan matter all the more.

## ADR-034: Gaps are masked, not imputed
- Date: 2026-12-06
- Status: Accepted (E0 gap decision in `docs/EXPERIMENTS_PLAN.md`)
- Decision:
  - Missing values, and values with an "exclude" flag, are left empty.
  - Models get a missing-value flag per input, and missing targets are masked out of the loss and of every score.
  - Gaps of 1–2 days inside an input window are filled by straight-line interpolation, **for inputs only**, using only values already available at the issue time. Targets are never filled.
- Consequences: No made-up values are scored. Models must cope with gaps, which matches live use, where reports arrive late or not at all.

## ADR-035: matplotlib for experiment report figures
- Date: 2026-12-06
- Status: Accepted
- Context: Every experiment report needs PNG figures (section 3 of the plan). The backend has no plotting library.
- Decision: Use matplotlib, pinned in `requirements.txt`, only in scripts that write reports. The API never imports it.
- Consequences: It's the standard Python plotting library and installs from wheels. Figures stay simple PNGs that render on GitHub.

---

## ADR-036: LightGBM as a baseline model
- Date: 2026-12-06
- Status: Accepted (plan E1 decision)
- Decision: add `lightgbm==4.7.0` for the gradient-boosted baseline in E1.
- Consequences: E1 showed it is no better than ridge on this small data, so it stays a reference baseline only.

## ADR-037: Message passing written in plain PyTorch; PyTorch Geometric not installed
- Date: 2026-12-06
- Status: Accepted (refines ADR-028)
- Context: the graph has 21 nodes and fits in one small adjacency matrix. `torch==2.15.0` installs from a CPU wheel on Python 3.14.
- Decision: write the few lines of message passing directly in `app/forecast/neural_models.py`. Do not install PyG.
- Consequences: one dependency fewer. Revisit if a graph with thousands of nodes (reach level) is needed.

## ADR-038: Sentinel-1 reach water joins the as-of dataset (version 2)
- Date: 2026-12-06
- Status: Accepted
- Decision: `scripts.build_forecast_dataset` now also reads `sentinel1_reach_water`. One value per reach and day (the pass that saw most of the strip); `node_id` holds the reach id. A value is assumed known 72 h after 00:00 UTC of the pass day (minimum lag 3 days). The frozen file is now `observations_4950843294d9.csv`.
- Consequences: the 72 h delay is an assumption to verify. The E0 file `observations_9b70d2cb1f16.csv` is kept for reproducing E0.

## ADR-039: Models predict the log change from the last known flow; folds and selection rules
- Date: 2026-12-06
- Status: Accepted (plan E2 scaling decision, refines ADR-033)
- Decision:
  - Targets are `log1p(observed) - log1p(last known)`, so 0 is persistence. Neural targets are divided by the training spread per series and lead.
  - Five folds, one held-out year each. 2022 and 2025 are primary; 2023, 2024 and 2026 are supplementary.
  - Settings are chosen inside each fold on the supplementary years only, with fits that also leave the fold's test year out and a 30-day purge. Architecture choices (hidden size, learning rate) were made on the supplementary folds only.
- Consequences: log-space training emphasises relative errors; scores are still in cfs.

## ADR-040: Sentinel-1 analyses use full-coverage passes only
- Date: 2026-12-06
- Status: Accepted (suggested by the EO-1 run)
- Decision: passes with `covered_fraction` below 0.9 are left out of peaks and models, and flood area is reported as "at least X km2 on date D", never as the true peak.

---

## ADR-041: The regulation-aware routing network is a research model, not the main forecaster
- Date: 2026-12-06
- Status: Accepted (E8 result)
- Decision: keep `app/forecast/routing_model.py` as the physically structured research model. It did not beat the ridge baseline (E8), so the ridge-based models stay the reference for the risk layer.
- Consequences: its value is the diagnosis (release decisions, not routing, limit skill) and plausible response to larger flows. Revisit when barrage outflows and longer records exist.

## ADR-042: A dark gauge is never replaced by the average
- Date: 2026-12-06
- Status: Accepted (E5 result)
- Decision: when a gauge is missing, the forecast must either estimate the missing features from the remaining gauges (fill-first) or use a model trained with random gauges hidden (node dropout with a "was missing" flag). Mean-filling is not allowed.
- Consequences: the plain ridge lost all skill with one gauge missing; both remedies kept most of it (`experiments/reports/E5/`).

## ADR-043: Peak-weighted ridge is the candidate baseline for the main stem
- Date: 2026-12-06
- Status: Accepted as a candidate (E9 result)
- Decision: for Jinnah and Chashma, ridge with sample weights that grow with flow rank (1 to 5) is preferred over plain ridge. Scaled-event augmentation is used only for pass-through reaches, never at dams. Tree models are not used for extrapolation.
- Consequences: gains are consistent in 2022 and 2025 but untested by bootstrap; confirm when more flood years exist.

## ADR-044: Chronos-Bolt zero-shot forecasts, as a benchmark only
- Date: 2026-12-06
- Status: Accepted (E10)
- Decision: add `chronos-forecasting==3.0.0` (with the pinned packages in `requirements.txt`) and use `amazon/chronos-bolt-tiny` and `-small` (Apache-2.0, weights from the Hugging Face Hub, not committed) only to benchmark. They are not part of the forecasting path.
- Consequences: roughly 220 MB of weights on first run; `from_pretrained` is not yet pinned to a revision (`a0e552de` tiny, `772f3d25` small).

## ADR-045: GloFAS values for the target day are labelled as not available at issue time
- Date: 2026-12-06
- Status: Accepted (E11)
- Decision: any use of the GloFAS reanalysis for the day being forecast is labelled "not available at issue time (upper bound)". The legal use is lag 5 days or more. GloFAS reanalysis adds no skill at gauged nodes.

---

## ADR-046: CMAL probabilistic head with adaptive conformal intervals
- Date: 2026-12-06
- Status: Accepted as the interval design to carry forward (E6 result)
- Decision: the probabilistic head is a mixture of 3 asymmetric Laplace distributions on the E2 hybrid (ridge forecast plus a small network), trained by negative log-likelihood. Intervals are wrapped by adaptive conformal inference (AgACI over step sizes 0.005, 0.01, 0.02, 0.05), updated daily per node and lead using only forecasts whose target day is already observed. Frozen calibration sets are not used: they lost coverage in 2022.
- Consequences: coverage at Low and above is near 0.7 at the 80% level, below nominal; coverage at High and above cannot be estimated (5 High days). A flow-dependent scale head is the next step. Probabilities for flood categories come from a 27-level quantile grid and are scored with Brier and ranked probability scores.

---

## ADR-047: Open-Meteo ERA5-Land and ECMWF archive as experiment inputs (files, not the database)
- Date: 2026-12-12
- Status: Accepted for Round 3 experiments only (S1, S2); the developer asked for it
- Decision: temperature, snow and rain at 16 fixed points are read from Open-Meteo's archive API (ERA5-Land) and previous-runs API (ECMWF IFS forecasts, from Jan 2024). No key or account is used. Raw responses are cached in `data/openmeteo/raw/` and daily tables written to `data/derived/openmeteo/`; nothing is loaded into PostgreSQL. ERA5-Land values are treated as known 5 days late. Data are CC BY 4.0 and non-commercial use only, so attribution is required and a commercial product would need a licence check.
- Consequences: a product version needs a decision on a supported source and a real-time feed (the archive is not the live feed).

## ADR-048: Back-fill missing WAPDA days from the "last year" columns
- Date: 2026-12-14
- Status: Accepted (refines ADR-017; numbered 048 because ADR-028 to ADR-047 are taken on the unmerged `experiments` branch)
- Context:
  - Every WAPDA day sheet also gives level (col D), inflow (col K) and total outflow (col W) for the same date one year earlier. These can fill about 467 days that have no sheet of their own, including Jul 2021 – Jun 2022 (GitHub issue #2).
  - Where both exist, the copies match the real values in about 97% (level), 93% (inflow) and 97% (total outflow) of cases, so they must stay distinguishable from real values.
- Decision:
  - **Same table, same source, with a flag.** Back-filled rows go into `daily_observations` under `wapda_hydel_synopsis`, flagged `from_last_year_column`. Only level, inflow and total outflow are filled; turbine and other outflow and the irrigation indent stay empty.
  - **Real sheets always win.** A back-filled row is kept only when no real row exists for that station and day.
  - **Disagreements are listed, not stored.** Where a real row exists and a value differs, the real value is kept and the difference goes to `data/wapda/processed/backfill_disagreements.csv`.
  - **29 Feb is skipped.** A sheet dated 29 Feb has no matching day a year earlier.
  - **Same checks and flags as real rows.** A back-filled row inherits the flags of the sheet it came from (e.g. `repeated_previous_day`) and goes through the same suspect-value checks. `source_file` and `sheet` name that later sheet.
- Consequences:
  - About one extra year of measured history, mostly before Jul 2022.
  - **Availability:** a back-filled value was published one year after the day it describes, with the sheet in `source_file`/`sheet`. Backtests that replay a past day must treat it as available from that later sheet, never from the day itself.
  - Models can leave back-filled rows out by filtering on the flag.

## ADR-049: Link PMD rain stations to node catchments
- Date: 2026-12-14
- Status: Accepted (refines ADR-023, which deferred the link; numbered 049 because ADR-028 to ADR-048 are taken on unmerged branches)
- Context:
  - Models work per node, so PMD rainfall is unusable until each station is tied to the node(s) its rain drains to (GitHub issue #3).
  - Catchments are nested: a station near Gilgit drains to Tarbela first, then to every node below it.
  - `imerg_rainfall` already stores both a full-catchment and a local-area value per node (ADR-022).
- Decision:
  - **Store both link types,** to match IMERG. A new table `rain_station_nodes` holds one row per station, node and `area_type`:
    - `catchment`: the node's full catchment contains the station (all nodes downstream of it);
    - `local`: the station lies in the node's local area, between that node and the next nodes upstream (at most one node).
  - A station in no catchment gets no rows, i.e. it is outside the river network.
  - **Same catchments as IMERG.** The station is placed in the 0.05° GloFAS cell containing its coordinates, and the cells come from tracing the GloFAS v4.0 flow-direction map (ADR-022).
  - **The link is recomputed, not edited.** `python -m scripts.link_pmd_stations` replaces the whole table. Links are deleted with their station, so after re-running `ingest_pmd` the link script must be run again.
  - **The hand-made `basin` tag is kept for now.** The link script lists stations where it disagrees with the computed link, for review.
- Consequences:
  - Station rainfall can be grouped per node the same way as IMERG.
  - Station coordinates are approximate (about ±5 km). The link script lists stations near a catchment edge, where a small error could change the link, so coordinate checks can start there.

## ADR-050: FFC annual peak flows, transcribed by hand into their own table
- Date: 2026-12-15
- Status: Accepted (numbered 050 because ADR-028 to ADR-047 are taken on the unmerged `experiments` branch)
- Context:
  - Measured flow covers only the 6 WAPDA nodes, from 2021 (with back-fill). Issue #8.
  - The FFC annual reports have a table of each site's yearly peak flow and its date, for 19 of our nodes. It's in two editions: the 2023 report (Table 3.11, years up to 2023) and the 2025 report (Table 16.13, up to 2025).
  - The PDF text layer of these tables is scrambled. Values come out in the wrong rows, e.g. Kalabagh's 2023 value lands in Tarbela's row, so automatic parsing would store wrong numbers silently.
  - The two editions don't always agree. In 2022 the 2025 edition looks shifted by a row at the Chenab sites.
- Decision:
  - **Transcribe by hand, then check by script.** Values and dates for 2010–2025 are copied from the page images into `data/ffc/transcribed/annual_peaks.csv`, exactly as written. Every value was confirmed to appear in its page's text. No PDF library is added.
  - **Compare the two editions, then store one row per node and year.** A new table `ffc_annual_peaks` holds the value and date as written and parsed, which edition it came from, flags and the source page. The rule for which copy is kept:
    - a value with no exclude flag beats a broken one, e.g. the 2023 edition's `528,698` beats the 2025 edition's cut-off `5,28,68`;
    - where both are good and agree within 1%, the newer (2025) edition is kept;
    - where both are good but disagree, the 2025 copy is kept, flagged `editions_differ` and excluded, because we can't tell which is right.
    - The other edition's values stay in the review file (`data/ffc/processed/peaks_review.csv`, with a `kept` column), not in the table.
    - Sites that aren't our nodes (Jassar, Ravi Syphon, Shahdara, Madhopur) are not stored.
  - **Flag, never correct** (as in ADR-017):
    - excluded: `no_reading`, `odd_digit_grouping` (e.g. `34,0864`), `date_year_mismatch`, `suspect_vs_upstream` (a peak more than 3× the nearest usable upstream peak; both rows of the pair are flagged, because we can't tell which is wrong) and `editions_differ`;
    - kept: `date_unreadable` and `date_outside_monsoon`.
- Consequences:
  - Measured peaks for 19 nodes over 16 years, about ten times the peak record WAPDA gives.
  - Peaks only: one value per year, not a daily series. Training needs the daily tables (issue #7).
  - The table has no duplicates. The second copy of each year is only in the review file, so re-checking an edition means re-running the script, not querying the table.
  - Whether a peak is inflow or outflow isn't stated. At the WAPDA nodes it matches WAPDA's daily maximum within a few percent in most years.
  - A new edition of the report means transcribing its new columns and re-running `python -m scripts.ingest_ffc_peaks`.

## ADR-051: pdfplumber for reading PDF tables
- Date: 2026-12-15
- Status: Accepted
- Context:
  - The FFC annual flood reports hold daily flows as tables inside text PDFs (GitHub issue #7).
  - Plain text extraction (`pdftotext -layout`) puts many values beside the wrong date, up to several rows off.
- Decision: Use `pdfplumber`. It reads the table's drawn grid lines, so each value stays in its own row. It installs from wheels with pip.
- Consequences:
  - It reads the daily tables of the 2014–2018 and 2020–2023 reports.
  - It only helps where a table has grid lines and a sound text layer. Other reports must be checked before they are trusted.

## ADR-052: FFC daily flows in their own table, on FFC's own dates
- Date: 2026-12-15
- Status: Accepted (follows ADR-019)
- Context:
  - FFC's annual reports table daily flood-season flows for 19 of our 21 nodes; WAPDA covers only 6.
  - FFC prints a date and a 06:00 reading time. At Tarbela, Chashma and Mangla in 2022 its inflows are mostly WAPDA's values for the **previous** day. At Jinnah they match WAPDA on neither day. The other barrages can't be checked.
- Decision:
  - **Own table,** `ffc_daily_flows`: one row per node and date, with `reading_time`, `level_ft`, `inflow_cfs` (U/S), `outflow_cfs` (D/S), `flags`, `source_file` and `page`.
  - **FFC's own date is stored.** It is not shifted to line up with WAPDA. A few printed dates are mistyped (e.g. `17-Aug 23` in a September table). There the row's position gives the day, and the row is flagged.
  - **Reject, don't guess.** A report whose columns, dates or stations don't fit the expected shape stops the load with an error.
  - **Nowshera** has one flow value (a river gauge, not a barrage). It is stored as `inflow_cfs`, with `outflow_cfs` empty.
  - **`NIL` is stored as 0.** Other text that isn't a number is stored as empty and flagged. Suspect values, and columns copied between stations, are flagged, never changed.
- Consequences:
  - Anyone joining FFC with `daily_observations` must allow for the one-day difference.
  - FFC is not an independent check on WAPDA where it repeats WAPDA's values.

## ADR-053: Dashboard forecasts from the FFC graph ridge, stored with their measured skill
- Date: 2026-12-16
- Status: Accepted for the demo (chosen under "use your best judgment"; review before merge)
- Context:
  - The dashboard needs a real 1–3 day forecast with a range. The FFC benchmark (branch `exp/ffc-benchmark`) found that a ridge regression on each node's own flow plus its measured upstream gauges beats persistence at every lead across the 19 FFC nodes (median pNSE 0.14 / 0.19 / 0.23).
  - It still loses to persistence at some nodes and leads (e.g. Islam, Kotri, Trimmu, Taunsa at 2–3 days).
- Decision:
  - **Model:** per node and lead, StandardScaler + RidgeCV on 7 daily lags of log1p flow at the node and at its 1-hop measured upstream nodes (passing through nodes without enough data), plus sin/cos day of year. Code: `app/forecast/graph_ridge.py`.
  - **Honest test:** every forecast is made by a model trained without its own flood season (leave one season out over 2014–2018 and 2020–2023, Jul–Oct). The timing rule is ADR-031's: issued 08:00 PKT on the day after the last known value.
  - **Served model:** for each season, an inner leave-one-season-out on the other seasons decides ridge or persistence (ridge only if its pNSE there is above 0). The same inner run gives the 80% range (10th–90th percentile of truth ÷ forecast).
  - **Storage:** two tables, `forecasts` (one row per node, issue day and lead) and `forecast_skill` (pNSE against persistence, range coverage overall and on flood days, per node and lead). Built by `python -m scripts.build_forecasts`, which replaces both.
- Consequences:
  - The Model performance page shows the served forecast's median pNSE. The per-station scores, including negative ones, are in `forecast_skill` and the API but no longer on the station card. Flood-day range coverage is about 62–65%, not 80%.
  - Forecasts exist only for Jul–Oct of the FFC seasons. The 2022 replay (ADR-054) is covered; live forecasting is not built.

## ADR-054: The dashboard replays the 2022 flood season from memory
- Date: 2026-12-16
- Status: Accepted for the demo (review before merge)
- Context:
  - No data source is live, and the most complete season (FFC, WAPDA, IMERG and Sentinel-1 all present) is 2022.
  - The database is remote (Supabase); each query costs about 0.5 s, so per-request queries made pages slow (1–6 s).
- Decision:
  - The API serves a replay window, 2022-07-07 to 2022-10-31 by default (`REPLAY_FIRST_DAY` / `REPLAY_LAST_DAY`). It starts on 7 July because the readings start on 1 July and a forecast needs 7 days of them; the charts still show the earlier readings. `/timeline` returns it; any `day` outside it is a 422.
  - At startup the API reads the window's readings (FFC where it has the node, else WAPDA), forecasts, skill, IMERG local rain and Sentinel-1 passes into memory once (`app/twin/replay_store.py`). Requests only filter those tables (10–200 ms).
  - Every answer for day D uses only what was known by 08:00 PKT on D+1: readings up to D, rain up to D−1, satellite passes taken at least 72 h earlier. Only `outcome` looks ahead.
- Consequences:
  - Restart the API after `build_forecasts` or a data load.
  - Moving to live data later means replacing the store loader, not the routes.

## ADR-055: Risk and alert rules
- Date: 2026-12-16
- Status: Accepted for the demo (review before merge)
- Context: the dashboard needs a category, reasons and alerts per reach, matched to published flood limits.
- Decision:
  - **Limits:** FFC's flood classification page (`app/forecast/reference/ffc_flood_thresholds.csv`, retrieved 2026-12-06). These differ from the PMD-FFD table in `docs/DATA.md` at Panjnad and for Exceptional at Warsak and Nowshera.
  - **Where a reach is judged:** at its upstream node. Category now = latest measured inflow (at most 2 days old); peak = highest forecast over the next 3 days. No limits or no reading → not assessed (left out), never Normal.
  - **Reasons:** the 3-day change if at least 5%, the limit the forecast passes (or the flow is above), and one sentence with the forecast's measured skill, or that it did not beat "no change".
  - **Alert (changed 2026-12-17):** when the reach is at Low or above, now or at the forecast peak, against its own site's limits. Worded as "Flow is at the … flood level" or "Forecast to reach the … flood level", never as a warning.
    - The first rule, alerting only when the forecast was in a higher category than now, left out reaches already in flood.
    - The dashboard splits alerts into Low, Medium and High tabs (High also holds Very High and Exceptional) and opens on the most severe one that has alerts.
    - Low alerts are common, so they sit in their own tab. Share of days with at least one alert over the nine FFC seasons (Jul–Oct): Low and up 57%, Medium and up 18%, High and up 9%, Very High and up 2%.
    - Alerts are computed per day, not stored, so `/alerts?status=closed` is empty.
- Consequences: over the 2022 replay, 66 of 123 days have an alert, with at most 9 on one day. 35 days have one at Medium or above.
  - Alerts mostly report floods already under way. Over the nine seasons, the forecast flagged only 6% of the station-days that were below Medium and reached it within 3 days.
  - Kotri is the last node, so no reach is judged there and it never raises an alert.

## ADR-056: Gauge-off simulation on the map
- Date: 2026-12-17
- Status: Accepted for the demo (review before merge)
- Context: we want to show what Darya does when a gauge stops reporting. Experiment E5 found that filling the gap with an average ruins the forecast, and that estimating the gauge from the others keeps most of the skill.
- Decision:
  - **Estimate:** a ridge regression on the inflow at every other usable gauge (that day and the 3 days before) plus the time of year. Trained without the season shown.
  - **Forecast:** the ADR-053 model, unchanged, reads the estimate in place of the gauge. Only forecasts that read the gauge change: its own, and those of the stations directly below it.
  - **Comparison shown:** gauge on, off with the estimate, off with the gauge's average instead, and what happened.
  - **Gauges:** one at a time. First Taunsa, Guddu and Sukkur; ADR-058 extends it to all 19 FFC gauges.
  - **Worked out in advance** by `python -m scripts.build_gauge_off` into `data/derived/gauge_off/`, so the switch is fast and the shared database is unchanged. Without those files the switch is hidden.
  - **API:** `?gauge_off=<node>` on the dashboard routes, and `/gauge-off/<node>` for the explanation.
- Consequences:
  - Over nine held-out seasons the estimate is typically 6–8% off, and 4–7% too low on the highest flows. The day-3 forecast one station down goes from 6–10% error to 8–13%, against 13–29% with the average.
  - The estimate also reads the gauge downstream, so it is a same-day stand-in, not a forecast. It needs past readings from the station.
  - Experiment V1 (`apps/backend/experiments/reports/V1/`) failed: upper gauges alone can't replace the lower Indus. The simulation therefore covers one missing gauge, not a missing stretch.

## ADR-057: The dashboard leaves out the row FFC copied by mistake
- Date: 2026-12-17
- Status: Accepted for the demo (the lasting fix, a flag in the loader, is open in issue #13)
- Context: In the 2022 FFC report, 31 August repeats 1 August at Taunsa, Guddu, Sukkur and Kotri. It showed as a false drop of up to half at the flood peak, and the forecasts issued from it were far too low.
- Decision: When the API loads the replay, it leaves out those four readings, the forecasts issued from them the next morning, and the gauge-off estimates for that day. Code: `app/twin/copied_row.py`. The database is unchanged.
- Consequences:
  - On 31 August those stations show the 30 August reading with its date, and no forecast.
  - Forecasts issued 2 to 7 September still read the copied value as an older day, and the models were trained with it. Only a rebuild after the loader fix removes that.

## ADR-058: Every FFC gauge can be switched off, with its error shown
- Date: 2026-12-17
- Status: Accepted for the demo (review before merge)
- Context: ADR-056 offered only three gauges where the estimate is good, which hides where it fails.
- Decision: All 19 gauges with FFC daily flows can be switched off, one at a time. The station card gives the gauge's typical error, and the Model performance page shows all the results. Ghazi Barotha and Warsak are left out because FFC has no daily flows there.
- Consequences:
  - Typical error over nine seasons is 6–10% on the Indus from Tarbela to Sukkur, 10–24% at most other gauges, 31% at Kotri, 41% at Islam and 48% at Rasul. At Rasul and Sulemanki the highest flows come out about 63% too low.
  - Most gauges were further off in 2022, the season the dashboard replays: 11–25% from Tarbela to Sukkur and 66% at Kotri.
  - The day-3 forecast at the next station down gets at most about 3 points worse. Where filling with the average does equally well, the gauge simply matters little to that forecast.
  - Rebuild with `python -m scripts.build_gauge_off` (about 2 minutes), then restart the API.

## ADR-059: The gauge-off estimate also reads the release directly upstream
- Date: 2026-12-17
- Status: Accepted for the demo (review before merge)
- Context: At Rasul the estimate was typically 48% off. It read what flows into Mangla Dam, but Rasul receives what Mangla releases. At Kotri (31% off) it looked back 3 days, while the water takes about a week from Sukkur.
- Decision: Add the outflow of the gauges directly upstream, for the day and the 10 days before, to the ADR-056 inputs. One rule for every gauge. It was picked from four options on the 2014-2021 seasons only.
- Consequences:
  - Typical error: Rasul 48% to 19%, Kotri 31% to 16%, Khanki 18% to 13%, Qadirabad 21% to 16%, Sukkur 8% to 6%. Trimmu and Panjnad get about 1 point worse. Gauges with no measured release upstream do not change.
  - Islam (41%) is not helped, and its highest flows come out lower than before (42% too low, from 25%). Kotri was still 42% off in 2022. These figures replace the ones in ADR-058.
  - Errors are the median over days, as a share of the actual flow, so a small flow can show a very large percentage.

---

## Proposed (not yet decided)
| # | Proposal | Notes |
|---|---|---|
| P-1 | ~~**PostGIS** extension~~ | Accepted as ADR-026 |
| P-2 | ~~**PyTorch + PyTorch Geometric**~~ | Accepted as ADR-028 |
| P-3 | ~~**Rasterio / GDAL / GeoPandas**~~ | Accepted as ADR-020 |
| P-4 | ~~**MapLibre GL via react-map-gl**, OpenFreeMap basemap~~ | Accepted as ADR-010 |
| P-5 | **Scheduler** | APScheduler in its own worker container, or cron calling CLI scripts. Avoid Celery unless needed |
| P-6 | **Docker Compose** (db, backend, frontend) | Gives one-command start and a repeatable demo |
| P-7 | ~~**GloFAS reanalysis** as the historical fallback~~ | Accepted as ADR-021 |
| P-8 | ~~**Sentinel-1 access platform**~~ | Accepted as ADR-027 (Google Earth Engine) |
| P-9 | ~~**Frontend tooling**~~ | Accepted as ADR-011 (styling) and ADR-012 (data fetching) |
