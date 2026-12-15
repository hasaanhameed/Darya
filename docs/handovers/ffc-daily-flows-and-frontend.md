# Handover: FFC river data (issues #7 and #8) and the mid-defense frontend

**Status (2026-12-15, Rohail)**

| Work | Who | State |
|---|---|---|
| Issue #8: FFC annual peaks | Hasaan | In `main`, loaded into the dev database, issue closed |
| Issue #7: FFC daily flows | Rohail | In `main` (PR #10), loaded into the dev database. Merged without a review, so please look at the flag rules. Issue still open |
| Mid-defense frontend | Rohail | In `main` (PR #11). Runs on sample data, not connected to the API |

## The short version
- We had measured flow at **6 of 21 nodes, from 2022**. We now also have it at **19 nodes for nine flood seasons**: 2014–2018 and 2020–2023, July to October. That is 20,237 rows.
- We also have each year's peak flow at those 19 nodes for 2010–2025, from Hasaan's work on issue #8. The two sets agree well.
- The dashboard now has a day slider, station details, satellite flood water, rain, and pages for results and data sources. **Its river values, forecasts and alerts are still made up.**

---

## Part 1: FFC daily flows (issue #7)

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

### What is in the database
| Year | Rows | Nodes | Period |
|---|---|---|---|
| 2014, 2015, 2016, 2017 | 2,214 each | 18 (no Khanki) | 1 Jul – 31 Oct |
| 2018 | 2,033 | 19 | 1 Jul – 15 Oct |
| 2020, 2021, 2022, 2023 | 2,337 each | 19 | 1 Jul – 31 Oct |
| **Total** | **20,237** | | |

- There is one row per node and day, with no duplicates and no missing days in these periods. 19,509 rows have no flags.
- Re-running the command for a report replaces only that report's rows.
- Migration order: `3039bedb302e` → `c67951eaea53` (annual peaks) → `d41f7a9c2b60` (daily flows). The dev database is on the last one. **Any new migration must follow `d41f7a9c2b60`.**
- Ghazi Barotha and Warsak are not in the FFC reports. They still have WAPDA data only.

### Still to do
- [ ] **2012 and 2013:** the tables exist, but most pages have no dates. The parser needs a rule for those pages.
- [ ] **2019:** the report is a scan, so it needs OCR or hand copying.
- [ ] **Ask FFC** what the date and 06:00 reading time mean at the barrages.
- [ ] **Review the `suspect_…` rows** (about 260).

---

## Part 2: FFC annual peaks (issue #8, Hasaan)
A summary of Hasaan's work, from `docs/DATA.md` and ADR-050.

- **What it is:** each node's highest flow of the year and its date, for 19 nodes, 2010–2025. Table `ffc_annual_peaks`, 302 rows.
- **How it was made:** copied by hand from the page images of the 2023 and 2025 reports, because the text in those tables comes out scrambled. Where the two reports disagree by more than 1%, the row is flagged `editions_differ` and should be left out.
- **Commands:** `python -m scripts.ingest_ffc_peaks [--dry-run]`, then `python -m scripts.compare_ffc_peaks`.
- **Main result:** GloFAS (modelled flow) against 199 measured peaks:

| Rivers | GloFAS ÷ measured peak (median per node) |
|---|---|
| Chenab, Kabul and Jhelum (Marala, Khanki, Qadirabad, Nowshera, Mangla) | 0.32–0.59, far too low |
| Upper Indus (Tarbela, Jinnah, Chashma, Taunsa) | 1.03–1.18, about right |
| Lower Indus, Ravi and Sutlej | 1.45–4.12, too high |

- **How it fits with issue #7:** we used these peaks to check the daily flows. Use the peaks for how big a flood was, and the daily flows for how it developed.
- **Still to do:** the older flood years in the same tables (1973–2009) are not copied yet.

---

## Part 3: mid-defense frontend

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
- [ ] **Update `/results`** once the experiments are re-run with the FFC data. It says the current scores used only 6 stations.
- [ ] Build the `/alerts`, `/terms` and `/privacy` pages, and a phone layout.

---

## Part 4: review of the forecasting experiments (Ali)
We read through Ali's `experiments` and `feat/virtual-sensor-experiments` branches. Nothing was changed. Neither is merged into `main`. These are points to discuss:

- **The main result holds up:** a kernel version of the simple regression beats the plain one at Chashma (1 day ahead) and for Tarbela outflow (3 and 7 days ahead). It is unsafe at Mangla.
- **Forecast ranges are too narrow on flood days.** The 80% range is right on only 55–62% of them.
- **The 0.98 virtual-sensor score needs context.** It predicts GloFAS from GloFAS, not from a gauge, and a simple area-based shortcut already scores 0.96.
- **Check two things:** whether the gauge gap-filling test (B1) uses later years, and the broken run with a 5,532 mm error.
- **The virtual-sensor work has no write-up yet.**
- **The new FFC data can help:** the experiments had only 5 High flood days to test on. They can now be repeated with more years and more stations.
- **Transfer learning** (training on foreign rivers first) was discussed as an idea for dam inflows and 7–14 day forecasts. Nothing has been decided or built.

---

## Checks
- **Backend:** all 308 tests pass on `feat/ffc-daily-flows`, including the database tests. This was run before the last documentation-only commits.
- **Frontend:** the 10 tests, type check, lint and production build pass on `feat/mid-defense-frontend`.

## Open issues on GitHub
- **#7** (FFC daily flows): its "done when" list is met for 2022 and 2023. The remaining years are listed above.
- **#4** (FFC daily reports): not started. Less urgent now, but those reports could cover 2024 onward.
- **#9** (daily IRSA and FFC collector): not started. **Time-sensitive:** IRSA keeps only about 7 days online, so each day without it is lost.
- **#2** (WAPDA back-fill) is closed, but the database doesn't have the back-filled rows yet. The WAPDA load needs re-running by whoever has the workbooks.
