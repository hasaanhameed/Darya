# Experiments state (round 2)

Handover note for whoever continues the experiments, for example a cloud session. Plan: `docs/PLAN_ROUND2.md`.
Updated 12 Dec 2026. Branch: `experiments`.

## Done
- Round 1: E0 to E11 and EO-1. Reports in `experiments/reports/`, overall results in `SUMMARY.md`.
- **N3** forward-in-time evaluation: run and reported (`reports/N3/REPORT.md`). Main-stem ridge at lead 2 is 0.36 cross-validated and 0.23 forward.

## In progress
- **N2** WAPDA publication-time sensitivity: config `configs/N2.toml` and runner `scripts/run_experiment_n2.py` are committed but **never run to completion**. Run it first, check the output, write `reports/N2/REPORT.md`, then commit.

## Next, in order
1. N2 (above)
2. N4 dam release prediction (hurdle model; compare with "hold last release")
3. N5 heteroscedastic uncertainty (CMAL scale head plus AgACI)
4. N10 fair foundation-model row (ridge on own lags only)
5. N6 end-to-end backtest of the candidate system on 2025 and 2026

N1, N7, N8, N9 and N11 need new data and are not part of this round.

## Dataset and folds to use
- Frozen dataset: `data/derived/forecast_dataset/observations_4950843294d9.csv`, SHA-256 `4950843294d9d6d6fa992c7e872d60be96f9c8f4e1b9ef81a5792d8c09aaddcf`, 309,427 rows, built 2026-12-06. WAPDA ends 2026-10-07, GloFAS 2026-11-21, IMERG 2026-11-24, Sentinel-1 2026-10-31.
- The file is git-ignored. If it is missing, rebuild it from the database: `python -m scripts.build_forecast_dataset` (needs `DATABASE_URL` in `apps/backend/.env`; it overwrites the tracked `reports/E0/dataset_manifest.json`, so run `git checkout -- apps/backend/experiments/reports/E0/dataset_manifest.json` afterwards). Rebuilding was tested on 12 Dec 2026 and gives exactly the hash above (about 4 minutes). Check the printed hash still matches before using it. A different hash means a different dataset, so say so in the report.
- Folds (ADR-033): hold out one year with a 30-day purge. Primary test years 2022 and 2025; supplementary 2023, 2024, 2026 (the only years used to choose settings). Forward-in-time runs (N3) test 2024, 2025 and 2026 on earlier years only.
- Metric: persistence-NSE. A model is better only if its 95% block-bootstrap interval excludes 0 in both 2022 and 2025.

## How to run
From `apps/backend` with the venv active: `python -m scripts.run_experiment_n2` (or `n3`). Tests: `pytest -m "not integration"`. Outputs go to `experiments/reports/<ID>/` (tracked) and `experiments/runs/<ID>/` (git-ignored).

## Rules
Conventional Commits, one logical change per commit, commits under the developer's own identity. Never commit data, `.env`, model weights or `experiments/runs/`. Never word output as an official flood warning.
