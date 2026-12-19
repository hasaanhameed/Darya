# Virtual sensors: results so far (2026-12-14)

Branch `feat/virtual-sensor-experiments`, folder `experiments/virtual_sensors`.
Status when written: the rain sweep is finished. Flow B1 and B2 are finished. Flow B3 is running its last model
(transformer). Numbers come from `results/rain_leaderboard.csv`, `results/flow_b1_summary.csv` and
`results/flow_b2_summary.csv`. Each run used one seed, so differences under about 1-2% are not meaningful.

## Track A: rain virtual gauges (PMD daily rain, test years 2010-2015)
Every model is scored on the same 158,530 held-out station-days. The stations being scored were hidden during
training.

### Main leaderboard: best of each family

| Family | Best model | RMSE mm | r | KGE | Heavy ≥20 mm CSI | 2010 flood RMSE mm | Median station NSE |
|---|---|---|---|---|---|---|---|
| Classical | ordinary kriging | **5.82** | 0.680 | 0.54 | 0.31 | 17.9 | 0.380 |
| Classical | IDW (p=2) | 5.83 | **0.684** | **0.61** | 0.33 | 19.0 | 0.369 |
| ML | LightGBM (mm loss) | 5.84 | 0.680 | 0.57 | **0.34** | 19.1 | 0.366 |
| DL | neighbour attention, hurdle | 5.91 | 0.668 | 0.53 | 0.32 | 18.3 | **0.382** |
| GNN | graph transformer (kNN) | 6.02 | 0.659 | 0.51 | **0.34** | 18.4 | 0.346 |

- **Plain result: no learned model beats kriging or IDW.** The top three are within 0.5% of each other.
- DL and GNN models train for hours and still land slightly behind. The GNNs also over-predict rain (+18 to +24% bias).
- Heavy rain is hard for every model. Hit rate (CSI) is about 0.3 at 20 mm/day and about 0.2 at 50 mm/day.
- Monthly totals come out much better than single days (r ≈ 0.82). A virtual gauge is more trustworthy for monthly
  totals than for individual days.

### `allyears` variant (also train on visible stations' 2010-2015 days)

| Model | RMSE mm | vs main |
|---|---|---|
| MLP (mm loss) | **5.73** | was 6.15 |
| LightGBM (mm loss) | 5.78 | was 5.84 |
| ordinary kriging | 5.80 | was 5.82 |
| graph transformer (kNN) | 5.91 | was 6.02 |

Once learned models can see recent years from other stations, they edge past kriging, but only by about 1.4%. Part
of their weakness in the main run is drift between 1981-2009 and 2010-2015, not a lack of skill.

### Sparser networks (how many gauges are left)

| RMSE mm | main (all) | thin75 | thin50 | thin25 | block (whole regions hidden) |
|---|---|---|---|---|---|
| ordinary kriging | **5.82** | **5.93** | **6.12** | **7.09** | 7.54 |
| IDW (p=2) | 5.83 | 5.99 | 6.21 | 7.15 | 7.80 |
| LightGBM (mm) | 5.84 | 5.97 | 6.54 | 7.34 | 7.62 |
| MLP (mm) | 6.15 | 6.13 | 6.40 | diverged | **7.42** |
| graph transformer (kNN) | 6.02 | 6.22 | 6.57 | crashed | 7.98 |

- Kriging stays the best or near the best at every density. Learned models lose ground faster as gauges are
  removed. At thin25, LightGBM's heavy-rain CSI drops to 0.06, against 0.16 for IDW.
- `block` is where everything breaks: r ≈ 0.4 and median station NSE near 0. Hiding a whole region cannot be fixed
  by interpolation. The MLP has the lowest RMSE there but under-predicts by 13%, and kriging is better on r and
  KGE. This is the honest limit of rain virtual gauges.

## Track B: river-flow virtual gauges (6 WAPDA stations, median NSE over stations)

### B1: refill a WAPDA gauge while it is dark (leave-one-year-out)

| Model | NSE | KGE | MAPE % | High-flow bias % |
|---|---|---|---|---|
| MLP | **0.944** | 0.950 | **12.2** | -7.6 |
| SVR | 0.943 | **0.961** | 12.2 | -6.1 |
| GRU / LSTM / TCN / transformer | 0.927-0.929 | 0.95-0.96 | 12.5-12.9 | -5 to -7 |
| LightGBM | 0.908 | 0.942 | 16.2 | -6.5 |
| day-of-year climatology | 0.723 | 0.839 | 25.2 | -17.1 |
| GloFAS raw | 0.505 | 0.614 | 41.0 | -19.9 |

- **A strong, usable result.** Rebuilding a dark gauge from the other stations reaches NSE ≈ 0.94. That beats
  climatology (0.72) and raw GloFAS (0.50).
- A small MLP or SVR (about 20-100 s to train) matches the sequence models (1,000-4,400 s).
- Mangla is the weakest station (NSE 0.58-0.77) and Warsak is next. Every other station is above 0.9.
- Caveat: the "GloFAS bias-corrected" baseline in B1 (NSE 0.15) is worse than raw GloFAS. It applies one mean
  log-bias per station, which distorts high flows. Treat it as a weak baseline, not a real comparison.

### B2: a station that never had a gauge (leave-one-station-out)

| Model | NSE | KGE |
|---|---|---|
| GloFAS raw | **0.505** | 0.614 |
| GloFAS + median bias from other stations | 0.501 | **0.618** |
| random forest (best learned) | 0.338 | 0.482 |
| sequence models (LSTM, GRU, TCN, transformer) | -0.50 to -0.22 | below 0 |

- **No learned correction beats raw GloFAS.** With only 6 stations, a correction learned at 5 of them does not carry
  over to the 6th. For a truly ungauged site, raw GloFAS remains the fallback.
- Ghazi Barotha (a diversion barrage) fails for every model, with NSE from -25 to -48. GloFAS does not model the
  diversion. Mangla (a reservoir) is weak for the same reason, because regulation is not in the inputs.

### B3: GloFAS at a held-out river node from its graph neighbours
Still running. The transformer is the last model, and the other 11 models have finished training. Scores print to
`results/flow.log` when it ends.

## What is still missing
1. **B3 scores.** The run is in progress, and its final checkpoint also builds the figures (`make_figures.py`).
2. **graph_transformer_knn @ thin25 crashed.** At 25% density, one fold has no validation rows, so
   `torch.cat(errors)` gets an empty list (`run_rain_gnn.py:193`). The sweep is marked done but this cell is empty.
   Fixing it needs a guard on the validation split, then a rerun of that one cell.
3. **mlp_mm @ thin25 diverged** (RMSE 5,532 mm). Exclude it or rerun it with gradient clipping or another seed.
4. **Ensembles were not run.** `run_rain_ensemble.py` is not in `run_all_rain.sh`, so the leaderboard has no
   ensemble rows.
5. **One seed only.** For the paper, the main-table gaps (about 0.5-1.5%) need confidence intervals, for example a
   bootstrap over stations.

## Worth putting in the paper / mid defense
- **Headline 1 (rain):** under a strict hidden-station test, kriging and IDW match or beat 20+ ML, DL and GNN models
  on daily rain. Learned models gain about 1.4% only when given recent data. This is a clean and honest finding,
  and it justifies using kriging as the default rain virtual gauge in the twin.
- **Figure: density curve.** Plot RMSE (or heavy-rain CSI) against gauge density (all → 75 → 50 → 25% → block)
  for kriging, LightGBM and MLP. It shows how fast the network can degrade before virtual gauges stop being useful.
- **Headline 2 (flow, B1):** a dark WAPDA gauge can be refilled at NSE ≈ 0.94 with a cheap model. This is directly
  useful for the twin's state when a feed drops out.
- **Headline 3 (flow, B2):** for a site that never had a gauge, learned corrections do not transfer with only 6
  stations. Raw GloFAS stays the fallback, and regulated sites (barrage, reservoir) need their own handling. Good for
  the "limitations" slide.
- **Leave out:** the thin25 MLP and GNN cells, and the B1 bias-corrected GloFAS baseline. If it must appear, label it
  as a naive baseline.
- Wording reminder: these are research estimates, not official observations or warnings.
