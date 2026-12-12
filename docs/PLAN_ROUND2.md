# Round 2 plan: follow-up experiments (N1 to N11)

Written 12 Dec 2026. Work happens on the `experiments` branch only. Nothing is merged into `main`.

Research prototype. Nothing here is an official flood warning.

## Goal

Round 1 (E0 to E11, EO-1) found that peak-weighted ridge is the model to beat, that the real bottleneck is the dam release decision, and that the cross-validated scores are optimistic. Round 2 runs the follow-up experiments (N1 to N11) that can be done with the data we already have, in the order that gives the most information first.

## Order and checkpoints

Each checkpoint is one experiment: config, code, run, REPORT.md, then commits. Commits are small and one logical change each (feat, then docs). The existing `docs/PROGRESS.md` gets a dated line at the end.

| # | Experiment | Why this position | Needs new data? | Status |
|---|---|---|---|---|
| 1 | **N3** strict forward-in-time evaluation | Cheapest. Tells us how much every other score is inflated, so it frames the rest. | No | **Done and committed** (3 commits) |
| 2 | **N2** WAPDA availability sensitivity (sheet arrives 1 or 2 days later) | Tests the biggest unverified assumption. Also cheap. | No | Code committed; **not yet run** (the run was interrupted) |
| 3 | **N4** dam release prediction (hurdle model: will the release change, and by how much) | The real bottleneck from E8. Highest scientific value. | No | Not started |
| 4 | **N5** heteroscedastic uncertainty (flow-level inputs to the interval width) | Fixes the under-coverage at high flows found in E6. | No | Not started |
| 5 | **N10** fair foundation-model row (ridge on own lags only) | Small, closes an open comparison. | No | Not started |
| 6 | **N6** end-to-end backtest (peak-weighted ridge + fill-first + AgACI intervals + FFC categories, replaying 2025 and 2026) | Needs the results of N3, N4 and N5, so it goes last. | No | Not started |

## Checkpoint rules

- After each experiment: run the fast tests (`pytest -m "not integration"`), write `experiments/reports/<ID>/REPORT.md` with the question, setup, result table, what we found and limits, then commit.
- Commit pattern per experiment: `feat:` for code, `feat:` for the config and runner, `docs:` for the report. Changes to shared code (for example `panel.py`, `tabular.py`) go in their own `refactor:` commit with the tests passing.
- Use the same frozen dataset (`observations_4950843294d9`), the same folds and the same both-years significance rule as round 1. Report honestly when a result is not significant.
- After experiment 6: rebuild the leaderboard (`python -m scripts.update_leaderboard`), update `SUMMARY.md`, add a dated line to `docs/PROGRESS.md`, and commit.
- Never commit data, `.env`, model weights or `experiments/runs/`.

## Not run in this round, and why

| Item | Reason |
|---|---|
| N1 more gauges (Taunsa, Guddu, Sukkur, Kotri, Marala, Qadirabad, Trimmu, Panjnad) | The barrage records are not ingested yet. This is data work, not an experiment. |
| N7 archived rain forecasts, N8 GloFAS reforecasts | No archive and licence decision pending. |
| N9 snow and temperature | ERA5-Land not downloaded. |
| N11 Sentinel-1 accuracy assessment | Needs hand-labelled tiles, a HAND mask and a GFM comparison. |

## Decisions that still belong to the developer

1. First dashboard model: peak-weighted ridge (recommended) or the E2 hybrid.
2. Missing-gauge strategy: fill-first (recommended) or node dropout.
3. Interval method: CMAL + AgACI (recommended).
4. Whether to adopt a covariate-capable foundation model (needs an ADR).
5. GloFAS reforecast and rain-forecast archive licences.

## Results so far

**N3 (done):** on the main stem, cross-validated skill is too high by about 0.1 to 0.25. Ridge at lead 2 falls from 0.36 (cross-validated) to 0.23 (forward). Boundary inflows lose only 0.02 to 0.06. Headwaters stay near persistence forward. The "about 0.4" ridge figure from round 1 is therefore an upper bound. Report: `apps/backend/experiments/reports/N3/REPORT.md`.

**N2:** the runner `apps/backend/scripts/run_experiment_n2.py` and config `N2.toml` are committed, together with the two small shared-code edits it needs (a lag override in `panel.py` and a lag-aware last-known value in `tabular.py`). Defaults are unchanged and the forecast tests pass (108). The run itself has not finished, so there are no N2 numbers yet.
