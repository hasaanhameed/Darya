# Virtual sensors: estimating data where no gauge exists

Exploratory experiments. Nothing here is wired into the backend yet. The layout is provisional until
decision D3 (where research code lives) is recorded in `docs/DECISIONS.md`.

## Track A: rain virtual gauges (PMD, 1981-2015)
Estimate one day's rain at a station the model has never seen, from other stations that day.
- Stations are split into 5 folds. A fold's stations are hidden completely (never a target, never a neighbour).
- Train on 1981-2009, score on 2010-2015 (includes the 2010 flood). Only clean rows (`docs/DATA.md` exclude flags).
- Variants: `block` (hold out whole regions), `thin75/50/25` (remove gauges from the network),
  `allyears` (also train on visible stations' 2010-2015 days).

| File | Job |
|---|---|
| `extract_data.py` | Reads stations and clean rainfall from the dev DB into `data/derived/virtual_sensors/` |
| `rain_data.py` | Data matrix, folds, variants, test set, prediction files |
| `rain_metrics.py` | RMSE, KGE, wet/heavy-rain CSI, monthly totals |
| `run_rain_classic.py` | Nearest, IDW, climatology-aided IDW, ordinary kriging, thin-plate spline |
| `rain_features.py` | Neighbour features for learned models (cached per fold and variant) |
| `run_rain_ml.py` | Ridge, kNN, SVR, random forest, extra trees, hist-GBM, LightGBM (4 losses) |
| `run_rain_dl.py` | MLP, Deep Sets, neighbour attention, hurdle attention, FT-Transformer |
| `run_rain_gnn.py` | Masked-node graph models: Gaussian GCN, graph transformers (kNN and full) |
| `run_rain_ensemble.py` | Mean and fold-safe stacked ensembles |
| `score_rain.py` | Leaderboard -> `results/rain_leaderboard.csv` |

## Track B: river-flow virtual gauges
`run_flow.py`, data in `flow_data.py`.
- **B1** rebuild a WAPDA station's inflow while its gauge is dark (leave-one-year-out).
- **B2** a fully ungauged WAPDA station (leave-one-station-out; learns a GloFAS correction).
- **B3** GloFAS discharge at a held-out river node from its graph neighbours (leave-one-node-out).

## Running
From this folder, with the backend venv: `./run_all_rain.sh` (resumes: finished model folds are skipped),
`python run_flow.py b1 b2 b3`, then `python score_rain.py` and `python make_figures.py`.
`checkpoint_results.sh` re-scores and commits `results/` on a timer during long runs.

Predictions and feature caches are derived data and stay in `C:/Darya/data/derived/virtual_sensors/`.
