# E0: Data audit and as-of dataset

*Darya is a research prototype and decision-support tool, not an official flood-warning service. FFC categories here describe past data only.*

## 1. Answer
We asked what data Darya actually has for forecasting, and whether it can be fed to models without leaking future values. The answer is that **only 6 of the 21 nodes have measured flow, and only from Jul 2022**: Tarbela, Ghazi Barotha, Warsak, Jinnah, Chashma and Mangla.

- **Complete measured monsoons:** 2024, 2025 and 2026. 2022 is the July–September part of the first year, and 2023 is missing July and August.
- **Very little flood data.** Across all measured years, outflow reached the FFC **High** category on only **5 days**: Chashma (2) and Warsak (3), all in Aug 2022. At these 6 nodes, 2025 never went above Medium. Scores at High and above therefore can't be computed with any confidence.
- **Two measured series are not river flow.** Ghazi Barotha's figures are the power-channel flow (flat at about 60k cusecs). Jinnah and Warsak report inflow equal to outflow on 94–98% of days. Mangla's and Tarbela's outflows are mostly round thousands, so they look like set release figures.
- **GloFAS badly misses both test floods** where they mattered:
  - Qadirabad 2025: about 150k cusecs, against the FFC record of 1,077,951;
  - Nowshera 2022: about 56k, against 336k;
  - Kotri 2022: 1,001k, against about 626k.
- **The dataset is built and frozen,** with every value's availability time. The leakage tests pass.

How sure: the counts are exact for the data we hold. The release-time assumption (WAPDA out by 08:00 PKT the next day) is not yet confirmed.

## 2. Setup
| | |
|---|---|
| Dataset | `data/derived/forecast_dataset/observations_9b70d2cb1f16.csv` (git-ignored), 296,716 rows |
| sha256 | `9b70d2cb1f16c046a3f2f6e8190d033d1bdf455c96e9a55fec4fc55e2aa3ac94` |
| Built from | dev DB tables `daily_observations` (WAPDA), `glofas_discharge` (v4.0), `imerg_rainfall` (Late) |
| Code | commit `6b6e7d5` plus the uncommitted E0 changes (see `dataset_manifest.json`) |
| Config | `experiments/configs/E0.toml` |
| Seeds | none (no models trained) |
| Compute | dataset build 93 s, mostly the database read; audit under 1 min, laptop CPU |
| Commands | `python -m scripts.build_forecast_dataset`, then `python -m scripts.run_data_audit` (from `apps/backend`) |

**Long table columns:**
- `date` is the day the value covers.
- `available_at` is when the value became known (UTC).
- `quality_flag` is `ok` or `exclude`. Values are never changed.
- Each row also has `node_id`, `variable`, `value`, `unit`, `source`, `ingested_at` and `flags`.

`ingested_at` can't be used for the as-of rule, because every row was loaded in Oct–Nov 2026. `available_at` comes from the availability table instead (section 4.7).

| Source / variable | Rows | Excluded | Nodes | From | To |
|---|---|---|---|---|---|
| WAPDA `outflow_cfs` (total outflow) | 7,668 | 14 | 6 | 2022-07-01 | 2026-10-07 |
| WAPDA `inflow_cfs` | 7,668 | 24 | 6 | 2022-07-01 | 2026-10-07 |
| WAPDA `level_ft` | 7,666 | 37 | 6 | 2022-07-01 | 2026-10-07 |
| GloFAS `discharge_m3s` | 91,182 | 0 | 21 | 2015-01-01 | 2026-11-21 |
| IMERG Late `catchment_rainfall_mm`, `local_rainfall_mm` | 91,266 each | 0 | 21 | 2015-01-01 | 2026-11-24 |

**What the frozen dataset leaves out:**
- **Storage (MAF):** it is only in the single-day `Hydel` sheets, which aren't ingested.
- **PMD gauge rainfall:** it ends in 2015, before any measured flow, and stations aren't yet linked to catchments.

## 3. Figures
The standard model figures in plan section 3 (skill vs lead, heatmaps, performance diagram) start with E1. E0 has three data figures.

**Measured coverage.** 15 of 21 nodes are empty, and nothing is measured before Jul 2022.

![Gap heatmap](gap_heatmap.png)

**June–October flows in the two test seasons,** with FFC Low, Medium and High lines. GloFAS is converted to cusecs for display.

![Hydrographs](hydrographs_2022_2025.png)

**Inflow minus outflow by calendar month.** The dams fill from April to August and empty from October to February. The barrages show about zero, because they report pass-through.

![Withdrawal](withdrawal_by_month.png)

## 4. Data card

### 4.1 Years covered and missing days
| Node | 2022 | 2023 | 2024 | 2025 | 2026 (to 7 Oct) |
|---|---|---|---|---|---|
| Usable measured outflow days (all 6 WAPDA nodes, within ±1) | 155 | 119 | 363 | 364 | 276 |

July–September days missing, per year:

| 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| 1 (30 Aug, just after the peak) | 61 (no July or August) | 1 | 0 | 4 |

- No measured flow at all at Taunsa, Guddu, Sukkur, Kotri, Nowshera, Rasul, or any Chenab, Ravi or Sutlej node.
- GloFAS and IMERG cover all 21 nodes, every day from 2015.
- Full table: `measured_days_by_year.csv`.

### 4.2 Yearly peaks compared with FFC historic peaks
Measured peak outflow per year, in thousand cusecs, with the FFC historic peak from Annexure-I of 16-09-2025:

| Node | 2022 | 2023* | 2024 | 2025 | 2026 | FFC historic peak |
|---|---|---|---|---|---|---|
| Tarbela | 375 | 209 | 321 | 379 | 274 | 604 (2010) |
| Warsak | 133 | 47 | 63 | 49 | 57 | not listed |
| Jinnah (Kalabagh) | 420 | 314 | 383 | 453 | 434 | 950 (1942) |
| Chashma | 516 | 345 | 423 | 488 | 371 | 1,037 (2010) |
| Mangla | 38 | 45 | 70 | 35 | 65 | 1,090 (1992) |
| Ghazi Barotha | 61 | 62 | 63 | 62 | 61 | not listed (power channel) |

\*2023 has no July or August.

- No measured peak reaches two-thirds of its historic peak. The highest is Tarbela in 2025, at 0.63. The 2022 Chashma peak is half its 2010 record. Every model will be trained and tested well below the record range, so plan E9 (extrapolation) matters.
- **GloFAS peaks against historic peaks** (`yearly_peaks.csv`): the median year reaches 0.4–0.6 of the historic peak on the main Indus, but only 0.05–0.13 on the Jhelum and Chenab.
- **GloFAS in 2025:** Qadirabad 150k, against the record 1,078k. Panjnad 416k, against about 480k reported. So GloFAS can't stand in for the eastern-river flood.
- **GloFAS in 2022:** Kotri 1,001k, against about 626k, which is too high. Nowshera 56k, against 336k.

**Days at or above each FFC category, measured outflow** (`category_days_by_year.csv`):

| Node | Low | Medium | High | Very High+ |
|---|---|---|---|---|
| Chashma | 143 | 30 | **2** (2022) | 0 |
| Warsak | 164 | 9 | **3** (2022) | 0 |
| Jinnah | 126 | 18 | 0 | 0 |
| Tarbela | 70 | 2 | 0 | 0 |
| Mangla | 0 | 0 | 0 | 0 |

### 4.3 Readings above design capacity
- **Measured:** none at any of the 6 nodes.
- **GloFAS:** 3 days, Kotri 1 and Sidhnai 2. Both are modelled values, not readings.
- Every row is flagged in `capacity_exceedances.csv`. Nothing needed marking as censored.

### 4.4 Suspected rating-curve, unit or reporting problems
| Check | Finding | What it means |
|---|---|---|
| Ghazi Barotha flows | Flat at 58–63k cusecs every year | The power-channel flow, not river flow. **Not usable as a river-flow target** |
| Inflow = outflow | Jinnah 98% of days, Warsak 94%, Chashma 24% | Pass-through reporting. Canal withdrawal at these barrages can't be measured from WAPDA |
| Round thousands in outflow | Mangla 88%, Tarbela 72%, Chashma 14% | Release figures set by operators (stepped, e.g. Mangla 10,000 for weeks), not gauge readings |
| Chashma inflow ÷ Jinnah outflow, monthly | Median 0.98 (range 0.75–1.34, 42 months) | The units agree between neighbours. Single months drift by up to ±30% |
| Jinnah inflow ÷ (Tarbela + Warsak outflow) | Median 1.09 | About 9% more water arrives than leaves the two dams. That fits the Swat and other inflow between Warsak and the Indus |
| Measured inflow ÷ GloFAS, by year | Steady within each node (2023 is high because only Sep–Dec is covered); Warsak 1.4–2.5 | No sign of a unit or rating change between years. GloFAS runs low on the Kabul |
| WAPDA flags | 523 `outflow_sum_mismatch` (notes only); excluded: 14 outflow, 24 inflow and 37 level values | Already handled by ADR-017. Exclusions are under 0.5% |

No value looked like a unit slip (for example m³/s written as cusecs) beyond what ADR-017 already flags.

### 4.5 Barrage withdrawal (inflow − outflow)
Median inflow minus outflow by month, in thousand cusecs (`withdrawal_by_month.csv`):

| Node | Jan | Feb | Apr | Jun | Jul | Aug | Oct | Nov |
|---|---|---|---|---|---|---|---|---|
| Tarbela (dam) | 0 | −21 | +11 | +14 | +44 | +3 | −8 | −24 |
| Mangla (dam) | +3 | −26 | +16 | +9 | +20 | +23 | −26 | −22 |
| Chashma, Jinnah, Warsak | about 0 in every month | | | | | | | |

At the dams this is storage change: filling in spring and summer, emptying in winter. Real canal withdrawal can't be seen at the barrages, because WAPDA reports them as pass-through. **The withdrawal sink planned for E8 can't be trained from WAPDA.** It needs canal-head data from IRSA or the provinces.

### 4.6 River graph, node types and travel times
- **Graph:** `app/forecast/reference/river_edges.csv` has 20 directed edges, following `docs/ARCHITECTURE.md`.
- **Node types:** `node_types.csv` gives each node a structure (dam, barrage, headworks, gauge) and a report group:
  - headwater: Tarbela, Warsak, Mangla, Marala, Balloki, Sulemanki;
  - tributary;
  - main stem.
- All three dams are also headwaters here, so "dam" and "headwater" overlap.

**Travel times.** Each pair's best lag is found by correlating day-to-day changes in June–September, outside the test years. Published times are from Werner & van Dijk (2005).

| Pair | Published | Measured (r) | GloFAS (r) |
|---|---|---|---|
| Tarbela → Jinnah | 3 d | **1 d** (0.70) | 0 d (0.86) |
| Tarbela → Chashma | 3.5 d | **2 d** (0.63) | 1 d (0.87) |
| Jinnah → Chashma | 0.5 d | **0 d** (0.69) | 0 d (0.97) |
| Warsak → Jinnah (via Nowshera) | — | 1 d (0.24, weak) | 0 d (0.66) |
| Chashma → Taunsa | 2.5 d | no data | 1 d (0.95) |
| Taunsa → Guddu | 4 d | no data | 2 d (0.86) |
| Guddu → Sukkur | 1 d | no data | 1 d (0.97) |
| Sukkur → Kotri | 3 d | no data | 1 d (0.82) |
| Tarbela → Ghazi Barotha, Ghazi Barotha → Jinnah | 0 d, 3 d | meaningless (power-channel flow, r ≈ 0.1) | 0 d |

- **Measured lags are 1–1.5 days shorter than the published ones.** The published table is old. The 2010 measurement (Tarbela → Taunsa in about 3.75 days, against 6 published) also points to faster travel.
- Daily data can't resolve less than a day. Part of the gap may also be WAPDA's reporting day not lining up between sites.
- **GloFAS lags are shorter still.** GloFAS has no dams and routes fast, so its lags are only a rough hint for the 13 edges with no published time.
- Full table, all 20 edges: `travel_times.csv`.

### 4.7 Data-availability table and FFC thresholds
`app/forecast/reference/data_availability.csv`. A forecast is issued at 08:00 PKT (03:00 UTC) on day T (ADR-031).

| Source | Day covered | Known after | Latest day usable at issue |
|---|---|---|---|
| WAPDA level, inflow, outflow | WAPDA reporting day | 27 h after 00 UTC (next day, 08:00 PKT) *(to verify)* | T−1 |
| IMERG Late | UTC day | 38 h (day end + 14 h) | T−2 |
| GloFAS v4.0 | UTC day | 120 h (about 4 days behind) | T−5 |

`app/forecast/reference/ffc_flood_thresholds.csv` has the Low → Exceptional thresholds and design capacity for 20 nodes. They were read from the FFC "Flood classification of major rivers" page on 2026-12-06, and the historic peaks come from FFC Annexure-I (16-09-2025). Ghazi Barotha has no FFC row.

The live FFC page differs from the FFD table in `docs/DATA.md` (Oct 2026) at three sites:

| Site | FFD table in `docs/DATA.md` (Oct 2026) | FFC page (used here) |
|---|---|---|
| Panjnad | 150k / 250k / 400k / 550k / 700k | 150k / 200k / 300k / 450k / 600k |
| Warsak | Exceptional not listed | Exceptional 400k |
| Nowshera | Exceptional not listed | Exceptional 400k |

### 4.8 As-of window builder and leakage tests
- **Code:**
  - `app/forecast/asof_window.py`: inputs, targets and checks;
  - `app/forecast/normalisation.py`: scaling from training years only.
- **Gaps (ADR-034):** gaps of 1–2 days are filled for inputs only, between two values already available. Targets are never filled.
- **Tests:** `tests/forecast/` holds 28 tests, all passing. The key ones:
  - **A target shifted one day early is refused.** Day T−1 is already reported at issue time, so `LeakageError` is raised.
  - **An input not yet available is refused,** e.g. the issue day's own WAPDA value.
  - **Windows never contain the issue day or later.** IMERG for day T−1 is correctly hidden at 08:00 PKT.
  - **Test-season values can't change scaling statistics.** A 10⁹ spike in 2025 leaves the statistics unchanged, and asking for a test year as a training year raises an error.

## 5. What this means for E1, and surprises
1. **Scorable targets for now:** total outflow at Tarbela, Warsak, Jinnah, Chashma and Mangla, plus inflow at Tarbela and Mangla.
   - Leave **Ghazi Barotha out of scoring**, because its series is power-channel flow. ADR-032 needs this exception noted.
   - At Mangla, and largely at Tarbela, outflow is a release decision. Expect persistence to be very hard to beat there.
2. **Cross-validation (ADR-033) has very little data.** To score 2022, training has only the 2024 and 2026 monsoons and part of 2023. Expect wide intervals.
3. **Event scores at High+ aren't meaningful yet:** 5 High days in total, none in 2025 at the measured nodes. E1 should still report them, but with the counts and an explicit "not enough events" note. Medium (30 days at Chashma) is the highest category with usable counts.
4. **Use measured travel times (0–2 d) as priors on the measured reach,** not the published 3–3.5 d. Elsewhere, keep the published values and treat the GloFAS lags as hints.
5. **The 2025 eastern-river flood can't be studied with current data.** There is no measured flow on the Chenab, Ravi or Sutlej, and GloFAS misses that flood by a factor of 7 at Qadirabad. **Getting FFC/FFD barrage records (the DFSR and Annexure-I PDFs) is now the most valuable data task.**
6. **To verify with WAPDA:** what time the daily sheet is released, and whether a "day" means a 24-hour mean or a morning reading.
