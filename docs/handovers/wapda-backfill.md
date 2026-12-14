# Handover: WAPDA back-fill from the "last year" columns (issue #2)

**Status (2026-12-14, Rohail):** the code, tests and docs are done on branch `feat/wapda-backfill` (**not pushed yet**). The WAPDA load has **not been re-run**, because the WAPDA workbooks aren't on Rohail's machine. See "Next steps".
**Branch:** `feat/wapda-backfill`, started from `main` at `44dfc76`.

## What it does
Every WAPDA day sheet also gives level (col D), inflow (col K) and total outflow (col W) for **the same date one year earlier**. These now fill days that have no sheet of their own: about 467 days, including Jul 2021 – Jun 2022.

The rules are in ADR-048:
- **Same table, same source, with a flag.** Back-filled rows go into `daily_observations` flagged `from_last_year_column`.
- **Real sheets always win.** A back-filled row is kept only where that station and day has no real sheet.
- **Disagreements are listed, not stored.** Where both exist and differ, the real value is kept and the difference goes to `data/wapda/processed/backfill_disagreements.csv`.
- **29 Feb is skipped.**
- **Same checks as real rows.** A back-filled row keeps the flags of the sheet it came from and gets the usual suspect-value checks. Only level, inflow and total outflow are filled.
- **For forecasting (Ali):** a back-filled value was published one year *after* the day it describes, with the sheet named in `source_file`/`sheet`. Backtests that replay a past day must not use it before that date.

## Commits
| Commit | What |
|---|---|
| `docs: record WAPDA back-fill decision as ADR-048` | The decision. Numbered 048 because ADR-028 to ADR-047 are already used on the unmerged `experiments` branch |
| `feat: back-fill missing WAPDA days from the last-year columns` | `app/ingest/wapda/cleaning.py` + 10 tests in `tests/ingest/wapda/test_cleaning.py` |
| `feat: write WAPDA back-fill disagreements to a review file` | `scripts/ingest_wapda.py` prints the back-fill counts and writes `backfill_disagreements.csv` |
| `docs: document WAPDA back-filling in DATA, PROGRESS and backend guide` | New flag and rules in `docs/DATA.md`, one line in `docs/PROGRESS.md`, command table in `apps/backend/CLAUDE.md` |

Tests: `pytest -m "not integration"` gives 167 passed (157 before, plus 10 new).

## Next steps
1. **Put the 54 WAPDA workbooks in `data/wapda/`** (from the team drive).
2. **Dry run** from `apps/backend`: `python -m scripts.ingest_wapda --dry-run`. Check that:
   - about **467 days** are back-filled;
   - `backfill_disagreements.csv` looks sensible (roughly 3–7% of the checked values should differ);
   - the flag counts on real rows barely change. Back-filled days now count as neighbours in the suspect check, so a few real values near gaps may gain or lose a `suspect_*` flag.
3. **Real load:** `python -m scripts.ingest_wapda`. It replaces all WAPDA rows, so re-running never creates duplicates.
4. **Update the coverage table** in `docs/DATA.md` with the new numbers, then close issue #2.

## Why the database isn't enough
The re-run needs the raw workbooks. The database only holds each sheet's **current-day** values. The "last year" columns (D, K, W) were read but never stored, so the back-fill can't be built from the database.

## What's next
- **Issue #3 (PMD station links)** comes after this. It needs the GloFAS river-direction file (`data/glofas/raw/ldd_glofas_v4_0.nc`) to rebuild the catchments.
