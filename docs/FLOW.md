# Flow of operations

This file traces how every operation in Darya runs, from raw data to what the user sees. For each step it gives the trigger, the input, the output and the module responsible.
Everything here is **planned**. As steps get implemented, update them with real job names, schedules, tables and endpoints.

```mermaid
sequenceDiagram
  autonumber
  participant Sch as Scheduler
  participant Col as Collectors (ingest)
  participant Sat as Satellite processing
  participant Twin as Twin (PostgreSQL)
  participant Fc as Forecast
  participant Risk as Risk & alerts
  participant API as FastAPI
  participant UI as Dashboard
  Sch->>Col: run collector (per source cadence)
  Col->>Twin: normalized observations (+ flags)
  Sch->>Sat: new Sentinel-1 scene available
  Sat->>Twin: water / flood area per reach
  Twin->>Twin: new versioned reach state
  Sch->>Fc: daily forecast run (issue time t)
  Fc->>Twin: read state as of t
  Fc->>Twin: forecasts + uncertainty
  Twin->>Risk: forecasts + thresholds
  Risk->>Twin: risk levels, reasons, alerts
  UI->>API: map / reach / alerts requests
  API->>Twin: query
  API-->>UI: values with timestamps & units
```

## A. Ingestion (scheduled, per source)
| # | Step | Detail |
|---|---|---|
| A1 | Trigger | The scheduler runs each collector on that source's cadence. FFD and IRSA are daily. IMERG runs every few hours. GloFAS is daily. **WAPDA is a one-time historical load, run by hand:** `python -m scripts.ingest_wapda` from `apps/backend` (add `--dry-run` to only write `data/wapda/processed/review.csv`). **GloFAS** runs by hand until the scheduler exists: `python -m scripts.ingest_glofas --start YYYY-MM-DD [--end ...] [--dry-run]`, and the same for **IMERG** with `scripts.ingest_imerg` (after `scripts.build_node_catchments` once). **PMD rainfall is a one-time historical load (1981–2015), run by hand:** `python -m scripts.ingest_pmd` (add `--dry-run` to only write the review files in `data/pmd/processed/`). **FFC annual peaks are a one-time load from a hand transcription:** `python -m scripts.ingest_ffc_peaks` (ADR-050). |
| A2 | Fetch | Download the new data and store it **unchanged** in the raw area, recording source, URL or file and fetch time. |
| A3 | Parse | Turn the source format (xls, PDF, HTML, NetCDF, GRIB) into a DataFrame of records. WAPDA: `ingest/wapda/sheet_finder.py` and `sheet_parser.py`, rules in `docs/DATA.md`. GloFAS: `ingest/glofas/request_builder.py` and `file_downloader.py` fetch the files, and `grid_reader.py` reads each node's cell (`node_grid_cells.csv`). IMERG: `ingest/imerg/request_builder.py` and `file_downloader.py` fetch daily files through Harmony, and `catchment_averager.py` averages rain over each node's catchment and local area (weights from `catchment_builder.py`). PMD: `ingest/pmd/sheet_parser.py` turns each station-month row into day rows, and `station_names.py` matches names to `rain_stations.csv`. FFC: the peak tables are transcribed by hand (the PDF text is scrambled), then `ingest/ffc/peaks_reader.py` reads the CSV and `site_names.py` maps sites to nodes. |
| A4 | Validate | Check the date, unit and range, plus cross-checks such as total outflow = turbine + other. Flag problems; don't silently drop records. WAPDA: `ingest/wapda/cleaning.py`. GloFAS: `ingest/glofas/cleaning.py`. IMERG: `ingest/imerg/cleaning.py`. PMD: `ingest/pmd/cleaning.py` (ADR-024). FFC: `ingest/ffc/cleaning.py` (ADR-050) for annual peaks, `daily_flow_cleaning.py` (ADR-052) for daily flows. |
| A5 | Normalize | Map each record to a node id and a standard field name with its unit. Re-running must be safe: a source's loader replaces only its own rows (ADR-018). WAPDA: `ingest/wapda/load_to_db.py`. GloFAS: `ingest/glofas/load_to_db.py` replaces only the loaded days of its version; `ingest/imerg/load_to_db.py` does the same per run. PMD: `ingest/pmd/load_to_db.py` replaces both PMD tables in one transaction. FFC: `ingest/ffc/load_to_db.py` replaces `ffc_annual_peaks`; `load_daily_flows.py` replaces one report's rows in `ffc_daily_flows`. |
| A6 | Output | One table per source (ADR-019), each row with `observed_on`, `ingested_at`, `flags` (meanings in `docs/DATA.md`) and its file. WAPDA: `daily_observations`. GloFAS: `glofas_discharge`. IMERG: `imerg_rainfall`. PMD: `pmd_rainfall`, keyed on `station_id` from `rain_stations` (weather stations, not river nodes; ADR-023). `rain_station_nodes` links each station to the nodes its rain drains to (`python -m scripts.link_pmd_stations`, ADR-049). FFC: `ffc_annual_peaks`, one row per node and year (keyed on `year`, not `observed_on`; the two report editions are compared and one copy kept). |

## B. Satellite water detection (when a new Sentinel-1 pass covers a reach)
Runs by hand until the scheduler exists: `python -m scripts.ingest_sentinel1 --start YYYY-MM-DD --end YYYY-MM-DD [--dry-run]` (ADR-027). The reach strips come first, once: `python -m scripts.build_reaches` (ADR-025).

| # | Step | Detail |
|---|---|---|
| B1 | Discover | List the Sentinel-1 images over the study area for each month in Earth Engine, and group them into passes (`ingest/sentinel1/earth_engine_reader.py`, `pass_grouper.py`). |
| B2 | Preprocess | Earth Engine's images are already calibrated and in dB. Each pass is mosaicked, median-filtered against speckle and read at 40 m, only inside each reach strip. |
| B3 | Detect water | Otsu's method on pixels near the normal river's edge, with a −16 dB fallback (`water_threshold.py`). Add a U-Net trained on Sen1Floods11 later. |
| B4 | Separate floodwater | Subtract the normal river from JRC Global Surface Water (`seasonality` ≥ 10 months). |
| B5 | Output | One row per reach and pass in `sentinel1_reach_water` (water, normal water and flood area in km², coverage, threshold, flags), plus the images in `sentinel1_scenes` (`cleaning.py`, `load_to_db.py`). The change since the last pass is left to the twin (C). |

## C. Twin update (after A or B writes new data)
| # | Step | Detail |
|---|---|---|
| C1 | Collect | Gather the latest observations and water extents for each affected reach. |
| C2 | Version | Write a **new** state version. Keep the timestamp of every value so the UI can show how fresh it is. |
| C3 | Output | The current reach state plus its full history. Forecasts and the UI read from this. |

## D. Forecast run (daily, at issue time *t*)
| # | Step | Detail |
|---|---|---|
| D1 | Read | Read the twin **as of t**, using only data with `available_at ≤ t`. |
| D2 | Run models | Persistence, historical mean, regression, LSTM and GNN. The GNN uses the river graph. |
| D3 | Output | A `ForecastRun` with per-node values for 1–3 days ahead and an uncertainty range, written back into the twin. |

## E. Risk and alerts (after each forecast run)
| # | Step | Detail |
|---|---|---|
| E1 | Classify | Map the forecast flow to FFD flood categories (thresholds in `docs/DATA.md`). Sites without FFD limits use the normal range for that time of year. |
| E2 | Explain | Attach the main reasons, e.g. rising flow upstream, heavy recent rainfall, or level above the seasonal normal. Include the uncertainty. |
| E3 | Alert | Apply simple rules, such as a forecast crossing a category or a rapid rise, to raise or close alerts. |
| E4 | Output | `RiskAssessment` and `Alert` rows. |

## F. Serving and dashboard (on user request)
| # | Step | Detail |
|---|---|---|
| F1 | Open dashboard | The UI loads the river network, the current risk per reach and the active alerts from the API. |
| F2 | Select a reach | The reach panel shows current state, risk level, reasons, a chart of past and forecast values with an uncertainty band, and data freshness. |
| F3 | Time slider | Moves from the past, through now, to +3 days. The UI requests the state and forecasts for the selected time. |
| F4 | Alerts | The alert list links to the reaches concerned. |

## G. Offline operations (run by hand or as scripts)
| # | Operation | Detail |
|---|---|---|
| G1 | Historical backfill | Run the collectors over past dates: WAPDA archives from Jul 2022, GloFAS reanalysis from 2015, and IMERG. |
| G2 | Build the river graph | Build nodes and reaches from HydroRIVERS and the node list in `docs/DATA.md`. |
| G3 | Train | Train on past years. Keep the **2022 and 2025** flood seasons held out. |
| G4 | Backtest and evaluate | Forecasts: MAE, RMSE and NSE. Water masks: IoU, precision and recall. Alerts: precision and recall. Also run with and without the graph to measure what it adds. |
