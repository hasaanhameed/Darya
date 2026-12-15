# Rerun with the FFC daily flows (16 Dec 2026)

*Research prototype, not an official flood-warning service.* Branch `exp/new-nodes-rerun` (from `experiments`, with `main` and `feat/novel-methods-experiments` merged in).

## Is the new data visible?

| Table | Before | Now | Changed? |
|---|---|---|---|
| `daily_observations` (WAPDA) | 7,668 rows, 6 nodes | 7,668 rows, 6 nodes | No. The WAPDA back-fill on main is code only; the load has not been re-run |
| Frozen forecast dataset | `observations_4950843294d9`, 309,427 rows | Rebuilt: same hash, same rows | No. The builder does not read FFC |
| PMD rainfall (kriging inputs) | 618,589 clean rows, 114 stations | Identical, same coordinates | No. Kriging results (Track A, X1–X9) would reproduce exactly |
| `ffc_daily_flows` | not loaded | 20,237 rows, 19 nodes, Jul–Oct 2014–2018 and 2020–2023 (loaded 15 Dec) | **New.** 13 nodes had no measured flow before |

So the new nodes are in the database, but no earlier experiment could see them. The reruns below read `ffc_daily_flows` directly (cache: `experiments/virtual_sensors/extract_ffc_flows.py`).

## What changed against the 6-gauge results

| Experiment | 6 gauges (before) | 19 FFC gauges (now) | New result? |
|---|---|---|---|
| **B1** gauge goes dark (median NSE) | MLP 0.94; raw GloFAS 0.51 | MLP 0.75; raw GloFAS −0.10 | Same ranking. MLP above 0.6 at 16 of 19 nodes; fails at Sulemanki, weak at Kotri |
| **B2** ungauged node (median NSE) | Nothing beat raw GloFAS (0.50) | SVR 0.45, GPR 0.41, RF 0.38; raw GloFAS −0.10 | **Yes, reversed.** With 18 training nodes a learned GloFAS correction beats GloFAS. It still loses at the headwater dams (Tarbela, Mangla) |
| **B3** node from its neighbours (median NSE) | 0.96–0.98 against GloFAS as truth | 0.41–0.49 against measured flow; a simple upstream area ratio is best (0.49) | **Yes.** B3's near-perfect scores came from GloFAS being smooth, not from real rivers |
| **X3** Sentinel-1 rating curve, ungauged | 7 reaches; area + GloFAS median NSE 0.03 | 17 reaches (2022–2023); median 0.28; beats GloFAS-only in 7 of 17, worse in 1 | **Yes.** Water area tracks flow on open barrage reaches (rank 0.72), not below dams (0.28) |
| **R5F** kernel ridge vs ridge (`apps/backend/experiments/reports/R5F/REPORT.md`) | R5C: Chashma lead 1 and Tarbela outflow leads 3, 7 confirmed | Chashma lead 1 holds (+0.07, 8 of 9 seasons). Tarbela outflow is worse (−0.08, −0.13) | **Yes, partly against.** The Tarbela gain does not hold on Jul–Oct FFC seasons. Kernel ridge helps at leads 1–3 on regulated barrages (11 of 69 cells pass) and hurts at lead 7 |

## Caveats
- FFC covers only July–October, so its NSE is not directly comparable with full-year WAPDA scores.
- FFC values are assumed known a day later, like WAPDA. They come from annual reports, but FFC publishes the same readings daily in season. This is an assumption for the developer to confirm, not a recorded decision.
- B1–B3 left out the four sequence networks (LSTM, GRU, TCN, transformer). They never came first in the original runs and took about 90% of the time.
- B1 predictions were not saved (a crash after scoring, now fixed); B1 scores are complete.
- Outflow at Tarbela and Mangla matches WAPDA's previous day, so it is not independent there (ADR-052).

## Files
- Flow: `experiments/virtual_sensors/run_flow_ffc.py`, results `results/flow_b{1,2,3}_ffc_*.csv`
- X3: `experiments/novel_methods/x3_ffc_satellite_rating_curve.py`, results `results/x3_ffc/`
- R5F: `apps/backend/scripts/run_experiment_r5f.py`, config `experiments/configs/R5F.toml`
