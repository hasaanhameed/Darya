# Handover: WAPDA back-fill (issue #2) and PMD station links (issue #3)

**Status (2026-12-14, Rohail):** both issues have their code, tests and docs done, each on its own branch off `main`. **Both branches are pushed** (no pull requests opened yet). Issue #3's links are loaded into the dev database; issue #2 still needs the WAPDA workbooks. See "Next steps" under each issue.

| Issue | Branch | Decision |
|---|---|---|
| #2 WAPDA back-fill | `feat/wapda-backfill` | ADR-048 |
| #3 PMD station links | `feat/pmd-station-links` | ADR-049 |

ADR-028 to ADR-047 are already used on Ali's unmerged `experiments` branch, so these two start at 048.

---

## Issue #2: back-fill missing WAPDA days from the "last year" columns

### What it does
Every WAPDA day sheet also gives level (col D), inflow (col K) and total outflow (col W) for **the same date one year earlier**. These now fill days that have no sheet of their own: about 467 days, including Jul 2021 – Jun 2022.

The rules (ADR-048):
- **Same table, same source, with a flag.** Back-filled rows go into `daily_observations` flagged `from_last_year_column`.
- **Real sheets always win.** A back-filled row is kept only where that station and day has no real sheet.
- **Disagreements are listed, not stored.** Where both exist and differ, the real value is kept and the difference goes to `data/wapda/processed/backfill_disagreements.csv`.
- **29 Feb is skipped.**
- **Same checks as real rows.** A back-filled row keeps the flags of the sheet it came from and gets the usual suspect-value checks. Only level, inflow and total outflow are filled.
- **For forecasting (Ali):** a back-filled value was published one year *after* the day it describes, with the sheet named in `source_file`/`sheet`. Backtests that replay a past day must not use it before that date.

### Commits
| Commit | What |
|---|---|
| `docs: record WAPDA back-fill decision as ADR-048` | The decision |
| `feat: back-fill missing WAPDA days from the last-year columns` | `app/ingest/wapda/cleaning.py` + 10 tests in `tests/ingest/wapda/test_cleaning.py` |
| `feat: write WAPDA back-fill disagreements to a review file` | `scripts/ingest_wapda.py` prints the back-fill counts and writes `backfill_disagreements.csv` |
| `docs: document WAPDA back-filling in DATA, PROGRESS and backend guide` | New flag and rules in `docs/DATA.md`, `docs/PROGRESS.md`, `apps/backend/CLAUDE.md` |

Tests: `pytest -m "not integration"` gives 167 passed (157 before, plus 10 new).

### Why it hasn't been loaded yet
The re-run needs the raw workbooks, which aren't on Rohail's machine. The database only holds each sheet's **current-day** values. The "last year" columns were read but never stored, so the back-fill can't be built from the database.

### Next steps
The code can be reviewed and merged now: it changes nothing in the database until the load is run. **Keep issue #2 open until steps 1–4 are done.**
1. **Put the 54 WAPDA workbooks in `data/wapda/`** (from the team drive).
2. **Dry run** from `apps/backend`: `python -m scripts.ingest_wapda --dry-run`. Check that:
   - about **467 days** are back-filled;
   - `backfill_disagreements.csv` looks sensible (roughly 3–7% of the checked values should differ);
   - the flag counts on real rows barely change. Back-filled days now count as neighbours in the suspect check, so a few real values near gaps may gain or lose a `suspect_*` flag.
3. **Real load:** `python -m scripts.ingest_wapda`. It replaces all WAPDA rows, so re-running never creates duplicates.
4. **Update the coverage table** in `docs/DATA.md` with the new numbers, then close issue #2.

---

## Issue #3: link PMD stations to node catchments

### What it does
Each PMD rain station is now linked to the river nodes its rain drains to, using the same GloFAS catchments as IMERG (ADR-022). A new table, `rain_station_nodes`, holds one row per station, node and type:
- `catchment`: every node the station's rain eventually reaches (e.g. a Gilgit station → Tarbela, Jinnah, Chashma … Kotri);
- `local`: the first node it reaches (at most one; Gilgit → Tarbela).

A station that drains to none of our nodes gets no rows. Links are deleted with their station, so **after every `ingest_pmd` load, re-run `python -m scripts.link_pmd_stations`**.

### Commits
| Commit | What |
|---|---|
| `fix: read the GloFAS flow-direction map under either variable name` | The public download (`ldd_4.0.nc` from ECMWF's ancillary-data server) names its data `Band1`, not `ldd`. `read_ldd` in `catchment_builder.py` accepts both; `build_node_catchments.py` uses it |
| `docs: record PMD station-to-node link decision as ADR-049` | The decision |
| `feat: add rain_station_nodes table` | Model + migration `3039bedb302e` + database tests |
| `feat: link PMD rain stations to node catchments` | `app/ingest/pmd/station_linker.py` + 10 tests |
| `feat: add PMD station link command and loader` | `scripts/link_pmd_stations.py`, `load_station_links` in `app/ingest/pmd/load_to_db.py` + database tests |
| `docs: document PMD station links in DATA, FLOW, PROGRESS and backend guide` | Rules and first-run results in `docs/DATA.md` |
| `docs: record the PMD station links load` | Docs say the links are loaded |

Tests: `pytest -m "not integration"` gives 170 passed; the 10 database tests for the new table and loader pass too.

### Loaded into the dev database (2026-12-14)
- Migration `3039bedb302e` is **applied** and `rain_station_nodes` holds **623 links**. Re-running the load gives the same 623 (no duplicates).
- **Heads-up:** the dev DB is now on migration `3039bedb302e`, which exists only on `feat/pmd-station-links` until it is merged. Running `alembic` from another branch will say it can't locate that revision. Data and queries are unaffected. Any new migration elsewhere should set `down_revision = "3039bedb302e"`.

### First results (approximate coordinates)
- The rebuilt catchments match GloFAS's upstream areas within 0.1% at all 21 nodes, so the downloaded map is the right one.
- **95 of 120 stations** link to a node (623 links). The other 25 are the coast, Thar, western Balochistan and the lower Sindh plains.
- Balloki has the most local stations (18), because 14 are Lahore city gauges.
- **23 stations sit near a catchment edge**, so a ±5 km coordinate error could change their link. These are the ones to check first; the other ~70 linked stations are deep inside one area.
- **8 hand-made basin tags disagree with the link:**
  - Sibi, Ziarat and Khuzdar (tagged `outside`) drain to Kotri on the GloFAS map.
  - Bahawalpur Airport, Khanpur, Rahim Yar Khan, Padidan and Nawabshah (tagged `indus`) drain to no node, because on the GloFAS map those flat plains don't reach a river node.
- Full list: `data/pmd/processed/station_links_review.csv` (run the dry run to create it).

### Coordinate check of the 23 near-edge stations (2026-12-14)
Compared against the WMO station register (OSCAR) and NOAA's station list, then re-linked with the official coordinates to see whether anything changes. Both registers round to the nearest minute (about 1.8 km), and some WMO entries are clearly wrong (Murree, Sukkur and Sialkot Airport are 30–46 km off), so they don't simply replace our values.
- **17 stations: confirmed.** Official coordinates give the same link: Babusar Top, Bahawalnagar, Bahawalpur, Bhakkar, Chakwal, Chakwal (MUR), Kohat, Kot Addu, Lahore Airport, Mianwali, Murree, Okara, Risalpur, Rohri, Sahiwal, Sialkot Airport, Sukkur.
- **2 stations: not in either register** (local PMD gauges): Lahore Tajpura, Noorpur Thal.
- **4 stations: the link changes, so a person must decide:**

| Station | Ours → link | Official → link | Note |
|---|---|---|---|
| Mangla | 33.12, 73.64 → Mangla | 33.067, 73.633 (WMO 41576) → Rasul | Is the gauge at the dam or below it in Mangla Cantt? Below the dam, Rasul is right |
| Hyderabad | 25.38, 68.37 → Kotri | 25.383, 68.417 (WMO 41764) → none | 5 km apart on flat ground; the GloFAS map drains the eastern side to no node |
| Malam Jabba | 34.80, 72.57 → Nowshera | 34.75, 72.90 (WMO 41525) → Tarbela | The WMO point is in Shangla, not at Malam Jabba; likely a register error. Keep ours |
| Bahawalpur Airport | 29.35, 71.72 → none | 29.40, 71.783 (WMO 41701) → Panjnad | WMO gives the airport the same point as the city station; ours is at the real airport. Keep ours |

**Decision (2026-12-14, Rohail): keep our coordinates for all four, for now.** `rain_stations.csv` is unchanged. Mangla and Hyderabad stay open until someone confirms where the gauges are (Mangla: above or below the dam? Hyderabad: city or old airport?), on a map or with PMD.

### Next steps
1. **Review and merge `feat/pmd-station-links`** soon, because the dev DB already uses its migration.
2. **Confirm the Mangla and Hyderabad gauge locations** (see the table above). If a coordinate changes, fix `app/ingest/pmd/rain_stations.csv`, then re-run `ingest_pmd` and `link_pmd_stations`.
3. **Decide the 8 basin-tag disagreements:** keep the tag, or trust the link? Then close issue #3.

The GloFAS flow-direction file is not in git. Download it to `data/glofas/raw/ldd_glofas_v4_0.nc` from `http://cemsdata.data.compute.cci2.ecmwf.int/ancillary/glofas/ldd_4.0.nc` (21 MB, public).
