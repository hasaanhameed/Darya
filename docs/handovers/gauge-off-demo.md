# Handover: gauge-off simulation and the mid-defense demo

**From:** Rohail's session of 2026-12-17. **Needed for:** the mid-defense on Friday 18 Dec 2026, 10:00.
**Status:** the feature is finished and committed on local `main`. Nothing here is half done.

## How to work with Rohail
- Explain in very plain words, with everyday comparisons and short answers. Avoid jargon.
- Give only the current numbers. Don't bring up old versions of the model unless asked.
- Small commits on the current branch are fine. **Never push without asking.**

## What it does
On the map, "Turn a gauge off" hides one of the 19 FFC gauges. The station card then shows Darya's estimate for it, the actual flow, the past two weeks, and how the next station's forecast changes.

**How the estimate is made** (ridge regression, trained without the season shown):
1. Flow into the other gauges, that day and the 3 days before.
2. Water let out by the gauge directly upstream, that day and the 10 days before.
3. Time of year.

Decisions: ADR-056, ADR-058 and ADR-059 in `docs/DECISIONS.md`.

## Current numbers
Error = (estimate − actual) ÷ actual. "Typical" is the median day over 9 flood seasons: half of days are closer, half further off.

| Gauge off | Typical error | In 2022 |
|---|---|---|
| Guddu | 6% | 11% |
| Sukkur | 6% | 9% |
| Taunsa | 6% | 9% |
| Chashma | 7% | 12% |
| Tarbela | 10% | 11% |
| Jinnah | 10% | 27% |
| Khanki | 13% | 13% |
| Kotri | 16% | 42% |
| Rasul | 19% | 14% |
| Sulemanki | 20% | 35% |
| Nowshera | 22% | 29% |
| Trimmu, Panjnad | 25% | 39%, 32% |
| Islam | 41% | 45% |

All 19 are on the Model performance page (`/results`).

## Why some are still far off
- **Islam:** the river is nearly dry (about 2,200 cusecs), so missing by about 1,000 looks like a huge percentage.
- **Sulemanki:** we have no gauge above it. On 22 Aug 2023 the flow was 191,000 cusecs and the estimate was 18,000.
- **Sudden jumps:** errors are larger at almost every gauge when the flow changes by more than 30% in a day.
- **Kotri in September 2022 (likely, not proven):** floodwater spread over the land and drained back slowly.
- **Taunsa in August 2022 (likely, not proven):** about 95,000 cusecs more than at Chashma, probably from hill torrents, which we don't measure.
- **Trimmu, Panjnad, Nowshera:** no tested reason. Say so if asked.

On the highest flows the estimate is usually too low, so it is a temporary backup and not a replacement for a gauge.

## Experiment V1
It asked whether the four upper gauges alone can stand in for the lower Indus. It **failed** its pass rule, and the gauge-off feature does not use it. Message: we can cover one missing gauge, not a missing stretch of river. Report: `apps/backend/experiments/reports/V1/REPORT.md`.

## Demo
1. Open http://localhost:3000. It opens on **24 August 2022**, the flood.
2. Choose **Guddu** under "Turn a gauge off". Estimate 547,071 cusecs, actual 547,000. The near-exact match is partly luck: Guddu is typically 6% off.
3. Scroll the card, then click "Turn gauge back on".

Avoid Sulemanki on that day: its estimate is 120% too high.

## Running it
- **API**, from `apps/backend`: `.venv\Scripts\python -m uvicorn app.main:app --port 8000`
- **Dashboard**, from `apps/frontend`: `npm run dev`
- `apps/frontend/.env.local` must have `NEXT_PUBLIC_USE_SAMPLE_DATA=false`, or the gauge-off choice is hidden.
- On another laptop, first run `python -m scripts.build_gauge_off` from `apps/backend` (about 3 minutes), then start the API. Its output in `data/derived/gauge_off/` is not in git.
- Both servers were last started from Claude sessions and may stop when those close. Start them by hand before presenting.
- The background map needs internet.

## Where the code is
| Part | File |
|---|---|
| Estimate and forecasts | `apps/backend/app/forecast/gauge_off.py` |
| Build script | `apps/backend/scripts/build_gauge_off.py` |
| Simulated data for the API | `apps/backend/app/twin/gauge_off_store.py` |
| API routes | `apps/backend/app/routes/gauge_off.py` |
| Map choice and card | `apps/frontend/src/components/gauge-off/` |
| Results table (numbers typed in by hand, update after a rebuild) | `apps/frontend/src/app/results/page.tsx` |

## Open points
- **Other sessions are editing the same folder.** When this was written there were uncommitted changes to the risk assessment, map, logo and station card files. They are not part of this work: check `git status` and don't commit or undo them without asking.
- `SPARK_Budget_Template.xlsx` and `docs/handovers/ffc-copied-values-issue-13.md` are also uncommitted on purpose.
- The production build (`npm run build`) has not been confirmed. Use `npm run dev` for the demo.
- FFC's 31 Aug 2022 row is a copy of 1 Aug. The dashboard leaves it out (ADR-057), but the models were still trained with it. The lasting fix is issue #13.
- The `exp/ffc-benchmark` branch was not on GitHub when last checked. Ask Ali.

## Last checks (2026-12-17)
299 backend tests and 14 frontend tests passed. The 57 database integration tests were not run. The Rasul and Guddu cards were checked in a browser.
