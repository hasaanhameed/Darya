# Experiments state (rounds 2 to 6)

Handover note for whoever continues the experiments, for example a cloud session. Plans: `docs/PLAN_ROUND2.md` to `docs/PLAN_ROUND6.md`.
Updated 12 Dec 2026 (after R8, Round 6 complete). Branch: `experiments`.

## Done
- Round 1: E0 to E11 and EO-1. Reports in `experiments/reports/`, overall results in `SUMMARY.md`.
- **N3** forward-in-time evaluation: run and reported (`reports/N3/REPORT.md`). Main-stem ridge at lead 2 is 0.36 cross-validated and 0.23 forward.

## Done (continued)
- **N2** WAPDA publication-time sensitivity: run and reported (`reports/N2/REPORT.md`). A sheet one day late makes the main-stem lead-1 forecast worse than timely persistence; all 24 main-stem delay costs are significant in both years.
- **N4** dam release prediction: run and reported (`reports/N4/REPORT.md`). The hurdle model ties ridge; the move itself is barely predictable; the hard hurdle is a safe fallback at Mangla.

- **N5** heteroscedastic intervals: run and reported (`reports/N5/REPORT.md`). A flow-level multiplier is about 1; scaled + AgACI equals AgACI; keep CMAL + AgACI. Uses stored E6 forecasts (copy `runs/E6/quantiles.npz` and `quantile_rows.csv.gz` from the base checkout if missing).

- **N10** fair foundation-model row: run and reported (`reports/N10/REPORT.md`). On equal information Chronos is indistinguishable from an own-lags ridge; the E10 gap was the upstream inputs. Needs stored E10 forecasts (`runs/E10/forecasts.csv.gz` from the base checkout).

- **N6** end-to-end backtest: run and reported (`reports/N6/REPORT.md`). Candidate system is about 10% better than calibrated persistence on CRPS and category probabilities in both years; 80% intervals under-cover on flood-level days; fill-first rescues Chashma when Tarbela is dark. Round 2 is complete.

- **Rounds 3 to 5** (S1 snow and degree-day features, S2 archived ECMWF rain forecasts, S3 GloFAS-prior ridge, S4 GloFAS seasonal-change column): all run and reported (`reports/S1` to `S4`). None met its pre-registered bar. Weather inputs come from Open-Meteo files in `data/derived/openmeteo/` (`python -m scripts.ingest_openmeteo`, ADR-047).

- **Round 6** (R1 online learning, R2 combination, R3 error correction, R4 pooling, R5 kernel ridge and analogues, R5C confirmation, R6 full-pool switch, R7 HBV model with ESP, R8 transfer from GloFAS): all run and reported (`reports/R1` to `R8`, `R5C`). Only **R5C** passed: kernel ridge confirmed at Chashma lead 1 and Tarbela outflow leads 3 and 7 on 2022, 2024, 2025 and 2026. R7 and R8 read ERA5 from 2000 (`python -m scripts.ingest_openmeteo`, about 10 minutes).

## Next, in order
The write-up (`docs/PAPER_DRAFT.md`). No further experiment is queued. The developer chooses the next direction. Open questions are in `docs/PLAN_ROUND2.md`.

N1, N7, N8, N9 and N11 need new data and are not part of this round.

## Working copy
The `experiments` branch is checked out in `C:\Darya`. A session in a git worktree cannot edit there, so work was done from a worktree at a detached HEAD on `origin/experiments`, pushing with `git push origin HEAD:experiments` (fast-forward only). `data/` is a junction to `C:\Darya\data`. Pull `experiments` in `C:\Darya` to catch up.

## Dataset and folds to use
- Frozen dataset: `data/derived/forecast_dataset/observations_4950843294d9.csv`, SHA-256 `4950843294d9d6d6fa992c7e872d60be96f9c8f4e1b9ef81a5792d8c09aaddcf`, 309,427 rows, built 2026-12-06. WAPDA ends 2026-10-07, GloFAS 2026-11-21, IMERG 2026-11-24, Sentinel-1 2026-10-31.
- The file is git-ignored. If it is missing, rebuild it from the database: `python -m scripts.build_forecast_dataset` (needs `DATABASE_URL` in `apps/backend/.env`; it overwrites the tracked `reports/E0/dataset_manifest.json`, so run `git checkout -- apps/backend/experiments/reports/E0/dataset_manifest.json` afterwards). Rebuilding was tested on 12 Dec 2026 and gives exactly the hash above (about 4 minutes). Check the printed hash still matches before using it. A different hash means a different dataset, so say so in the report.
- Folds (ADR-033): hold out one year with a 30-day purge. Primary test years 2022 and 2025; supplementary 2023, 2024, 2026 (the only years used to choose settings). Forward-in-time runs (N3) test 2024, 2025 and 2026 on earlier years only.
- Metric: persistence-NSE. A model is better only if its 95% block-bootstrap interval excludes 0 in both 2022 and 2025.

## How to run
From `apps/backend` with the venv active: `python -m scripts.run_experiment_n2` (or `n3`). Tests: `pytest -m "not integration"`. Outputs go to `experiments/reports/<ID>/` (tracked) and `experiments/runs/<ID>/` (git-ignored).

## Rules
Conventional Commits, one logical change per commit, commits under the developer's own identity. Never commit data, `.env`, model weights or `experiments/runs/`. Never word output as an official flood warning.
