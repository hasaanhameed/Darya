# Handover: FFC daily flows (issue #7) and the mid-defense frontend

**Status (2026-12-15, Rohail):** both pieces are built and pushed, each on its own branch, and waiting for review.

| Work | Branch | State |
|---|---|---|
| FFC daily flows, issue #7 | `feat/ffc-daily-flows` | Loaded into the dev database. Includes the latest `main` (Hasaan's annual peaks) |
| Mid-defense frontend | `feat/mid-defense-frontend` | Runs on sample data; not connected to the API |

**Merge `feat/ffc-daily-flows` first.** The frontend branch was started from it and contains its first 8 commits. A trial merge of the two had no conflicts.

## The short version
- We had measured flow at **6 of 21 nodes, from 2022**. We now also have it at **19 nodes for nine flood seasons**: 2014–2018 and 2020–2023, July to October. That is 20,237 rows.
- The daily values agree with the yearly peaks Hasaan copied by hand from other FFC tables.
- The dashboard now has a day slider, station details, satellite flood water, rain, and pages for results and data sources. **Its river values, forecasts and alerts are still made up.**

---

## Part 1: FFC daily flows

### What we did
1. Downloaded the FFC annual flood reports for 2011–2024. Issue #7 listed 2019 as not found and 2024 as a broken link; both are online.
2. Built a parser for the daily tables. It finds each station's columns from its heading, so it handles each year's layout. If a table doesn't fit, it stops with an error instead of guessing.
3. Added cleaning that flags problems and never changes a value.
4. Added the table `ffc_daily_flows` (migration `d41f7a9c2b60`, after Hasaan's `c67951eaea53`) and loaded nine years into the dev database.

### Read this before using the data
- **At Tarbela, Chashma and Mangla, FFC's date is one day later than WAPDA's.** FFC repeats WAPDA's inflow from the day before. Shift the date before joining the two, and don't use FFC to check WAPDA there. Checked for 2022 and 2023 only.
- **Jinnah is a separate reading,** typically about 5% from WAPDA's inflow.
- **Don't use Panjnad's outflow for July 2022.** The report prints a copy of Khanki's inflow there. It is flagged.
- **Short floods are underestimated.** There is one reading a day, so the top of a fast flood can be missed. Marala 2014 reaches 562,800 cusecs here, but its peak was 858,000. Use `ffc_annual_peaks` for peak size.
- **Filter on `flags` with care.** Some `suspect_…` values are typos and some may be real.
- **Flood season only.** There is nothing for November to June.

### For Hasaan
The annual peak tables don't say whether a peak is inflow or outflow. They are most likely **outflow**: our daily outflow matches them best (median ratio 0.99), and the same tables in the 2021 and 2022 reports are headed "Outflow".

### For Ali
This gives the models measured flood-season data at 15 nodes that had none, and nine seasons instead of four or five. It includes the large 2014 and 2015 floods. The experiments have not been re-run with it.

### Where things are
| Piece | Where |
|---|---|
| Code | `apps/backend/app/ingest/ffc/`: `daily_flow_parser.py` → `daily_flow_cleaning.py` → `load_daily_flows.py` |
| Command | `python -m scripts.ingest_ffc_flows <report.pdf> [--dry-run]`, from `apps/backend` |
| Table | `app/models/ffc_daily_flow.py` |
| Tests | `tests/ingest/ffc/test_daily_flow_*.py`, `test_load_daily_flows.py`, with three real pages in `tests/fixtures/ffc/` |
| Raw PDFs (not in git) | `data/ffc/raw/annual_reports/`; download paths are in `docs/DATA.md` |
| Decisions | ADR-051 (`pdfplumber`, a new dependency) and ADR-052 (table and rules) |
| Details, checks and flags | `docs/DATA.md`, "FFC Annual Flood Report: daily flows" |

After pulling, run `pip install -r requirements.txt`. The dev database is already migrated and loaded.

### Still to do
- [ ] **2012 and 2013:** the tables exist, but most pages have no dates. The parser needs a rule for those pages.
- [ ] **2019:** the report is a scan, so it needs OCR or hand copying.
- [ ] **Ask FFC** what the date and 06:00 reading time mean at the barrages.
- [ ] **Review the `suspect_…` rows** (about 260).

---

## Part 2: mid-defense frontend

### What changed
- **Day slider** along the bottom. It sets the day for the whole page, and Play steps through the days.
- **Station panel.** Click a station to see its flow, level, flood limits, two weeks of flow, a 3-day forecast and upstream rain. The reach panel shows the same readings.
- **Forecast against what happened.** On past days, the chart also shows the flow that followed.
- **Satellite flood water** on the map, with a switch, and the history of passes in the reach panel.
- **Real river shapes** from our `reaches` table, instead of straight lines.
- **Honest styling.** Reaches based on modelled flow are dashed. Reaches we can't assess are grey and say "Not assessed", never "Normal".
- **Shareable links.** The chosen day and the open panel are kept in the URL.
- **New pages:** `/results` (real scores from Ali's experiments) and `/sources` (where the data comes from and how Darya works).
- **Next.js** updated from 16.4.2 to 16.5.1.

### What is real and what is made up
| Real | Made up (sample data) |
|---|---|
| Station list, FFD flood limits, river shapes, the `/results` scores, the `/sources` coverage | Every flow, forecast, rainfall, flood area and alert |

A banner says so while sample data is on.

### How to run
From `apps/frontend`: set `NEXT_PUBLIC_USE_SAMPLE_DATA=true` in `.env.local`, then `npm install` and `npm run dev`.

### Still to do
- [ ] **Build the API.** The backend has no endpoints yet. The paths and response shapes the dashboard expects are in `apps/frontend/README.md`.
- [ ] **Update `/results` and `/sources`.** They say only 6 of 21 stations have measured flow, which is out of date now that the FFC data is loaded.
- [ ] Build the `/alerts`, `/terms` and `/privacy` pages, and a phone layout.

---

## Checks
- **Backend:** all 308 tests pass on `feat/ffc-daily-flows`, including the database tests.
- **Frontend:** the 10 tests, type check, lint and production build pass on `feat/mid-defense-frontend`.

## Open issues on GitHub
- **#7** (this work): its "done when" list is met for 2022 and 2023. The remaining years are listed above.
- **#4** (FFC daily reports): not started. Less urgent now, but those reports could cover 2024 onward.
- **#9** (daily IRSA and FFC collector): not started. **Time-sensitive:** IRSA keeps only about 7 days online, so each day without it is lost.
- **#2** (WAPDA back-fill) is closed, but the database doesn't have the back-filled rows yet. The WAPDA load needs re-running by whoever has the workbooks.
