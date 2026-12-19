# Every Darya experiment, in one index

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

One row per experiment, from the first data audit (E0, 6 Dec 2026) to the hidden-barrage test (17 Dec 2026).
Each row gives the question, the verdict in a few words, and where the code, settings, pre-registration and
results are. **The verdicts are short summaries: quote numbers from the linked report, not from this page.**

Paths are relative to the repository root. Abbreviations: `R/` = `apps/backend/experiments/reports/`,
`C/` = `apps/backend/experiments/configs/`, `S/` = `apps/backend/scripts/`.

Verdict key: **Win** (passed its bar or clearly helped), **Negative** (failed its bar or did not help),
**Mixed**, **Descriptive** (no pass bar; measures something), **Not run**.

## How the experiments were run (common to all rounds)

- **No future data.** Every input carries the time it became known (`available_at`); a forecast issued on a day
  uses only values known by then. Rules: `docs/EXPERIMENTS_PLAN.md` §2, ADR-031, ADR-045, `apps/backend/app/forecast/asof_window.py`.
- **Frozen dataset.** Rounds E, N, S and R read one frozen file, `observations_4950843294d9.csv` (WAPDA, GloFAS,
  IMERG Late, Sentinel-1), described in `R/E0/` (`dataset_manifest.json`). The FFC rounds read `ffc_daily_flows`
  (19 nodes, Jul–Oct 2014–2018 and 2020–2023); the file hash is logged in `paper/run_artifacts/R5F/R5F_log.txt`.
- **Score.** Mostly pNSE = 1 − SSE(model) / SSE(persistence), so 0 means "as good as the last known flow".
  Folds and model-selection rules: ADR-033, ADR-039.
- **Pre-registration.** From Round 3 on, every bet's pass bar was committed before its run:
  `docs/PLAN_ROUND3.md` to `docs/PLAN_ROUND6.md` (with dated amendments), `experiments/ffc_benchmark/PLAN.md`,
  `experiments/gnn_travel_time/PLAN.md`, `docs/handovers/virtual-river-stations.md` (V1). The bar check itself is
  `apps/backend/app/forecast/preregistered_bar.py` (tested in `apps/backend/tests/forecast/test_preregistered_bar.py`).
  Rounds 3–6 pass only if a cell beats its bar forward in time in **both** 2025 and 2026.
- **Run outputs** (per-day forecasts) are git-ignored (ADR-027); reports, score tables and figures are committed.

## Round 1: baselines and the main forecasting families (E0–E11, EO-1), 6 gauged WAPDA nodes

Plan: `docs/EXPERIMENTS_PLAN.md`. Overview: `R/SUMMARY.md`, `R/LEADERBOARD.md` (+ `.csv`).
Code for every row: `S/run_experiment_<id>.py`, settings `C/<ID>.toml`, report `R/<ID>/REPORT.md` with figures.

| ID | Question | Verdict |
|---|---|---|
| E0 | What data exists, with availability times? | Descriptive. 6 of 21 nodes measured, from Jul 2022; 5 High-category days in total. Data card in `R/E0/` (`S/run_data_audit.py`) |
| E1 | How good are simple baselines? | Win for ridge on upstream flows: about +0.4 pNSE on the main stem at leads 1–3. LightGBM, trend, climatology, Muskingum do not beat it |
| E2 | Do neural sequence models add anything? | Negative. Pure networks ~0.1 on the main stem; ridge + neural residual only ties ridge |
| E3 | Does the river graph help? | Negative. Reversed and random graphs do as well |
| E4 | Where does rain help? | Mostly negative. +0.02 to +0.05 on the main stem; only perfect future rain (upper bound) helps clearly |
| E5 | Forecasting with gauges dark | Win for the remedies: plain ridge collapses; fill-first and node dropout keep 0.3–0.4 (ADR-042) |
| E6 | Are uncertainty ranges honest? | Mixed. CMAL + adaptive conformal (AgACI) best, 70–74% inside 80% ranges at Low+; frozen calibration fails in 2022 (ADR-046) |
| E7 | How much do observations correct a twin? | Descriptive. Gain 0.6–0.9 at lead 1, fades in 2–4 days; still below ridge |
| E8 | Regulation-aware routing network | Negative as a forecaster (0.26–0.32 vs 0.45); matches ridge given the true dam releases (ADR-041) |
| E9 | Forecasting beyond the training range | Mixed. Trees cannot extrapolate; peak-weighted loss helps (+0.07 main stem 2022, ADR-043) |
| E10 | Foundation model (Chronos-Bolt, zero-shot) | Negative. About persistence (ADR-044); ridge learning curve rises with years of data |
| E11 | GloFAS as a forecast | Negative. No skill at 1–3 days at gauged nodes; misses 2022 and 2025 peaks |
| EO-1 | Sentinel-1 water extent per reach | Descriptive. Shows the 2022 and 2025 floods; peaks are lower bounds; not a forecast input (ADR-040) |

## Round 2: operational realism (N2–N6, N10)

Report per ID in `R/<ID>/`, code `S/run_experiment_n<k>.py`, settings `C/N<k>.toml`.

| ID | Question | Verdict |
|---|---|---|
| N2 | What if the WAPDA sheet is published late? | Negative for late data: one day late makes the lead-1 main-stem forecast worse than timely persistence |
| N3 | Does cross-validation flatter real-time skill? | Descriptive. Main-stem lead 2: 0.36 cross-validated vs 0.23 forward in time |
| N4 | Hurdle model for dam releases | Negative. Ties ridge; whether a release changes is barely predictable |
| N5 | Flow-dependent interval widths | Negative. Multiplier ≈ 1; keep CMAL + AgACI (coefficients: `paper/run_artifacts/N5/`) |
| N6 | Whole system replayed in real time on 2025 and 2026 | Mixed. About 10% better CRPS than calibrated persistence in both years; 80% ranges cover only 55–62% on flood days |
| N10 | Chronos vs own-lags ridge, equal information | Descriptive. Indistinguishable; E10's gap came from the upstream inputs |

## Rounds 3–5: extra information (S1–S4), pre-registered, forward in time, both 2025 and 2026

Plans: `docs/PLAN_ROUND3.md`, `docs/PLAN_ROUND4.md`, `docs/PLAN_ROUND5.md`. All four are **Negative**.

| ID | Idea | Cells passing | Note |
|---|---|---|---|
| S1 | ERA5 temperature, snow and degree-day melt (ADR-047) | 0 of 6 | Jinnah early-melt gain matched by a placebo (other year's weather) |
| S2 | Archived ECMWF rain forecasts | 1 of 6 | The passing cell also passes with shuffled rain |
| S3 | Ridge shrunk toward a GloFAS-learned prior | 0 of 6 | GloFAS dynamics do not predict GloFAS a year later |
| S4 | Seasonal-change column from GloFAS | 0 of 6 | A gauge-based seasonal column helps Jinnah lead 14, a standard baseline |

## Round 6: every remaining family (R1–R8, R5C, R5F)

Plan: `docs/PLAN_ROUND6.md` (amendments 1 and 2 written before their runs). Code `S/run_experiment_r<k>.py`
(`r2_r3` shared), settings `C/R<k>.toml`, reports `R/R<k>/` (R2 and R3 have separate reports).

| ID | Family | Cells passing | Verdict |
|---|---|---|---|
| R1 | Online learning (weekly refits, recency weights) | 0 of 12 | Negative |
| R2 | Forecast combination with persistence | 0 of 12 | Negative |
| R3 | Error correction (newest known error) | 0 of 12 | Negative |
| R4 | Pooling across 7 series | 1 of 12 | Negative (control passes too) |
| R5 | Kernel ridge (RBF) and analogues | 1 of 12 | Negative on its bar, but kernel ridge positive at every main-stem cell |
| **R5C** | Kernel ridge confirmed on 2022 and 2024 (amendment 1) | **3 of 6** | **Win.** Chashma lead 1, Tarbela outflow leads 3 and 7, in all four years |
| R5F | R5C rerun on the 19 FFC gauges | 11 of 69 | Mixed. Chashma lead 1 holds (8 of 9 seasons); Tarbela outflow does **not** hold on Jul–Oct seasons |
| R6 | Full-pool switch to the inflow forecast | 0 of 8 | Negative |
| R7 | HBV-type snow and glacier model + ESP | 0 of 9 | Negative as a forecaster; simulates Tarbela inflow well (KGE 0.84–0.85; `paper/run_artifacts/R7/`) |
| R8 | LSTM pretrained on GloFAS, fine-tuned on gauges | 0 of 9 | Negative. Cross-basin transfer (Caravan) not run: no Indus stations, slow download |

## Virtual sensors: estimating data where no gauge exists (Tracks A and B)

Folder `experiments/virtual_sensors/` (README for the method; results in `results/`, figures in `results/figures/`).
Interim write-up: `paper/sources/md/virtual_sensors_interim_2026-12-14.md`.

| ID | Question | Verdict |
|---|---|---|
| Track A | Daily rain at a hidden PMD station (1981–2015; test 2010–2015), ~30 models from IDW and kriging to GNNs | Descriptive / mostly negative for complexity: the top models tie (RMSE ≈ 5.73–5.83 mm, r ≈ 0.68–0.69). `results/rain_leaderboard.csv` |
| B1 | Rebuild a WAPDA inflow while its gauge is dark | Win. MLP/SVR median NSE ≈ 0.94 (`flow_b1_summary.csv`); confirmed against hydrology standards in X10 |
| B2 | Fully ungauged WAPDA node | Negative on 6 gauges (nothing beat raw GloFAS, 0.50); **reversed** on 19 FFC gauges (SVR 0.45 vs raw GloFAS −0.10) |
| B3 | GloFAS at a node from its graph neighbours | Negative in hindsight: 0.96–0.98 against GloFAS-as-truth fell to 0.41–0.49 against measured FFC flow |
| FFC rerun | B1–B3, X3 and R5 on the 19 FFC gauges | See `experiments/FFC_RERUN.md` (`run_flow_ffc.py`, `results/flow_b*_ffc_*.csv`) |

## Novel methods (X1–X13, U1, W1–W3)

Folder `experiments/novel_methods/`; one script per ID (`x1_rain_ceiling.py` … `w3_rain_informed_alerts.py`),
results in `results/<id>/`, figures in `results/figures/`, the full answer table in its `README.md`.
Research notes with references: `research/warning_layer.md`, `research/ungauged_regions.md`.

| ID | Question | Verdict |
|---|---|---|
| X1 | Ceiling for a rain virtual gauge | Descriptive. Ceiling r ≈ 0.96; best model 0.68. The limit is gauge density, not the method |
| X1b | Two-scale (nested) correlogram for kriging | Win on dense networks (−0.053 to −0.056 mm); hurts on half density |
| X2 | Where to add gauges; do rules beat random? | Negative. Within noise of random per gauge |
| X3 | Sentinel-1 water area as a flow gauge | Mixed. Helps on wide braided reaches (+0.18, +0.24 NSE with GloFAS); useless in narrow channels. FFC version: `x3_ffc_satellite_rating_curve.py` (7 of 17 reaches better) |
| X4 | Are PMD readings booked on the wrong day? | Negative (a clean null): 89 of 91 stations line up on the same day |
| X5 | What did PMD's ~50 new gauges buy? | Descriptive. RMSE 5.49 → 5.24 mm; 34% of an optimal design of the same size |
| X6 | Honest ranges for virtual rain gauges | Win for Mondrian conformal: heavy-rain coverage 20% → 48% (still below nominal) |
| X7 | Heavy-rain probabilities; indicator kriging | Win for calibrated probabilities (Brier skill 0.33 at ≥ 20 mm); indicator kriging adds nothing |
| X8 | Choose the correlogram automatically | Mixed. Beats ordinary kriging on dense networks, still loses slightly on sparse ones |
| X9 | Find wrong gauge coordinates from correlations | Negative (a clear null): ~50 km resolution only |
| X10 | B1 gap-fill vs MOVE.1 and donor regression | Win. MLP 0.946 vs donor 0.694 and MOVE.1 0.640 median NSE, 5 seeds |
| X11 | Rain leaderboard on Indus-basin gauges only | Descriptive. Ranking unchanged (rank correlation 0.994) |
| X12 | Rain ensembles | Win, small. Best rain score so far (5.670 mm); deep models lose on sparse `thin25` |
| X13 | Robustness of X1b/X6/X7 over 5 station splits | Win. Kriging gains hold in all 5 splits |
| U1 | Rain where no gauge exists for 50–300 km (buffer CV, ERA5 merging) | **Not run.** Code and pre-written method only (`u0_fetch_era5_points.py`, `u1_ungauged_regions.py`) |
| W1 | Forecast-to-alert rules on WAPDA flows | Win. Probability + hysteresis: 85% of 66 events warned, 2.4 days ahead, 15% false episodes |
| W2 | GloFAS flood flags at unsensed sites | Negative-to-weak. 46–47% of Low events at best; no Medium-level day caught |
| W3 | Adding IMERG catchment rain to alerts | Mixed. Better probabilities, jumpier alerts (more false episodes) |

## FFC flood-season benchmark: eight pre-registered bets (19 FFC gauges, 9 seasons)

Plan with bars: `experiments/ffc_benchmark/PLAN.md`. Report: `experiments/ffc_benchmark/REPORT.md`.
Code: `run_bet1_leaderboard.py`, `run_bets_2_to_8.py` (+ `benchmark_data.py`, `benchmark_models.py`,
`extract_inputs.py`). Results: `results/`. Plain-language version: `paper/sources/md/ffc_benchmark_results.md`.
Assumes FFC values are known one day later (an assumption to confirm).

| Bet | Question | Result |
|---|---|---|
| 1 | Do upstream gauges improve forecasts? (19-gauge leaderboard) | Win: 7 of 13 nodes |
| 2 | Rising-day skill at the big downstream barrages | Win: Guddu, Sukkur, Kotri (pNSE +0.34 to +0.55 at lead 2) |
| 3 | Do flood waves travel at the published speeds? | Negative: 3 of 6 reaches |
| 4 | Warn 2 days before a flood starts | Negative: 20% hit rate |
| 5 | Does GloFAS (up to t−1) help? | Win: 10 of 18 nodes |
| 6 | Does Sentinel-1 water area flag a flood? | Negative: AUC ≥ 0.75 at 6 of 13 reaches (one short) |
| 7 | Predict dam releases a day ahead | Negative: 0 of 3 dams |
| 8 | Honest ranges on flood days | Negative: best 74% inside an 80% range |

## GNN with learned, flow-dependent travel times (G1–G4)

Plan with bars: `experiments/gnn_travel_time/PLAN.md`. Report: `experiments/gnn_travel_time/REPORT.md`.
Code: `gnn_data.py`, `gnn_model.py`, `run_gnn.py`, `run_baselines.py`, `score_gnn.py`. Results: `results/`.
Plain-language version: `paper/sources/md/gnn_travel_time_results.md`. 19 nodes, 9 seasons × 5 seeds.

| Bar | Result |
|---|---|
| G1 Beat ridge + upstream by 0.05 at lead 2 or 3 | Negative: +0.025 |
| G2 Rising-day skill at 2 of Guddu, Sukkur, Kotri | Negative: 0 of 3 |
| G3 Learned delays stable across seeds | Win, weak: stable, but mostly 0 days, unlike published delays. Delays are shorter at high flow on all 6 main-stem reaches in every seed |
| G4 Report every node and lead | Done: GNN below ridge at 45 of 76 node-leads; adding GloFAS makes it worse |

## Lower Indus stations without their own gauge (V1, hidden barrage)

| ID | Question | Verdict | Where |
|---|---|---|---|
| V1 | Can 4 upper gauges stand in for Guddu and Sukkur? (pass rule pre-registered; trained 2014–2021, tested 2022–2023) | **Negative.** Neither station beats delayed Chashma by +0.03 NSE in both years | `R/V1/REPORT.md`, `S/run_experiment_v1.py`, `docs/handovers/virtual-river-stations.md` |
| Hidden barrage | Rebuild each FFC barrage's inflow from gauges above and below it (12 sites, 9 seasons) | Descriptive. Main Indus Chashma–Sukkur NSE 0.93–0.98, honest 90% ranges; Punjab tributaries break down (0.23–0.80) from canal withdrawals, spills and side streams | `R/hidden_barrage/REPORT.md`, `S/run_experiment_hidden_barrage.py` |

## Results that reached the dashboard

The demo uses the graph ridge on FFC flows, with persistence where ridge does not beat it (ADR-053), FFC flood
limits for risk (ADR-055), and the gauge-off estimate built on the hidden-barrage idea (ADR-056, ADR-058, ADR-059).
These are application decisions, not separate experiments.

## Earlier syntheses

- `docs/PAPER_DRAFT.md`: first paper draft (12 Dec 2026), covering Rounds 1–6 only (before the FFC data).
- `experiments/FFC_RERUN.md`: what changed when the 19 FFC gauges arrived.
- `paper/sources/md/`: the team's own write-ups (see `paper/sources/README.md`).
