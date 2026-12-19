# Small run files

Experiment run outputs live in `apps/backend/experiments/runs/<ID>/` and are git-ignored (ADR-027): about 400 MB,
mostly per-day forecast tables, which count as derived data. Reports and score tables built from them are
committed next to each experiment. The few files here are small run records that no report copies:

| File | Experiment | What it is |
|---|---|---|
| `R5F/R5F_log.txt` | R5F | Run log: the FFC file hash used and each series and model completed |
| `EO1/run_summary.json` | EO1 | Dataset hash, seed, number of Sentinel-1 passes (all and full-coverage), run time |
| `neural/ridge_alphas.json` | E8 to E11 (neural round) | Ridge regularisation chosen per series and lead |
| `R7/calibration.json` | R7 | Conceptual-model calibration per series and held-out year: parameters, fit and test KGE |
| `N5/coefficients_scaled*.csv` | N5 | Interval-multiplier coefficients per fold, series, lead and nominal level |

They were copied from the run folders of the worktrees where each experiment ran, unchanged.
