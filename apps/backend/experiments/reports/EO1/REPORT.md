# EO-1: Sentinel-1 water extent per reach (what the product can and cannot do)

*Research prototype. This is not an official flood warning.*

## 1. Answer in plain words

We asked whether the Sentinel-1 water-per-reach product is a good baseline for flood extent, and whether river flow can predict the flooded area. The hand-labelled tiles, the HAND layer and the Copernicus GFM comparison do not exist yet, so **the accuracy of the flood maps themselves (CSI, F1, IoU) could not be measured**. This report only checks the product against itself and against flow.

- **The product shows the known 2022 and 2025 pattern.** In 2022 the lower Indus had by far the biggest flood area: Sukkur-Kotri peaked at 3,144 km2 on 30 Aug, 1.95 times the median peak of the other years, and Guddu-Sukkur at 1,014 km2 on 3 Sep (1.67 times). In 2025 the eastern rivers were the outliers: Marala-Khanki 3.4 times, Panjnad-Guddu 4.2, Sulemanki-Islam 2.7, Balloki-Sidhnai 2.6, Trimmu-Panjnad 1.9, with peaks from late Aug to mid Sep. Sindh was also above normal in 2025 (1.44 times) but less than in 2022. We are fairly sure of the pattern, but not of the km2 values (see the cautions below).
- **Satellite passes can miss the peak.** The Sentinel-1A-only 12-day repeat is per track. Overlapping tracks give a pass over a given reach every 4 days (median) in every year, but only 59% of passes see 90% or more of the strip. In 1 Aug to 30 Sep the longest wait between full-coverage passes was typically 10-11 days, up to 24 days (Sukkur-Kotri in 2025). Peak areas are therefore lower bounds, and a "peak date" is the date of the best pass, not of the flood peak.
- **Flow does not predict flood area well.** Fitted per reach and tested leave-one-year-out, the flow-to-flood-area models (log-log line, isotonic curve) are about as good as a day-of-year average. With GloFAS flow they beat the day-of-year average in only 7-8 of 20 reaches. With measured WAPDA flow they win in 4 of 7 reaches, clearly only at Chashma-Taunsa (R2 0.71 against 0.46) and Jinnah-Chashma. Holding the last pass constant is no better. Only 5 monsoons exist, and the 2022 and 2025 flood peaks were never measured by WAPDA in these reaches, so this is a weak test of flood behaviour.
- **Use it as a mapping and validation product, not as a forecast input.** Values arrive at least 3 days after the pass, passes are 4 to 24 days apart at full coverage, and the product adds nothing to the day-of-year average as a forecast of next-pass area.

## 2. Setup

| Item | Value |
|---|---|
| Dataset | `observations_4950843294d9.csv` (sha256 first 12: **4950843294d9**), read with `read_frozen` and `load_panel`; no database |
| Source | `sentinel1_edge_otsu_v1`, 4,237 reach-days (one pass per reach and day), 20 reaches, 1 Jun - 31 Oct of 2022-2026 |
| Full-coverage rule | `covered_fraction` >= 0.9 (same limit as the `partial_coverage` flag); 2,517 passes (59%) |
| Flow drivers | WAPDA `outflow_cfs` at a named node per reach (7 reaches, see `EO1.toml`), and GloFAS `discharge_m3s` x 35.3147 at the reach's end node (all 20 reaches) |
| Models | log-log line (`log(1 + area)` on `log(flow)`), isotonic curve (non-decreasing), day-of-year mean (+/- 10 days, other years), last full-coverage pass at least 3 days old in the same year |
| Validation | leave-one-year-out over 2022-2026 (each year predicted from the other four), all models scored on the same passes |
| As-of rule | Sentinel-1 is known 72 h after 00:00 UTC of the pass day (minimum lag 3 days, from `data_availability.csv`). The satellite value is the target here; only the "last pass" baseline uses it as an input, and it respects the 3-day lag. Same-day flow is used for the fit, so this is a mapping of flow to area, not a forecast |
| Seed | 20260206 (nothing random is used; set for the record) |
| Run | `python -m scripts.run_experiment_eo1`, about 11 s. Config `experiments/configs/EO1.toml`; raw predictions in `experiments/runs/EO1/` (git-ignored) |

**Out of scope (no data):** hand-labelled tiles, HAND masking, Copernicus GFM comparison, pixel scores by land type. They need new inputs and a decision on access.

## 3. Data audit of the product

![Passes and revisit gaps](fig1_passes_and_revisit_gaps.png)

- **Passes:** 4,237 reach-days, a nearly constant 833-864 per year (about 42 per reach per season, 25 at Mangla-Rasul, Panjnad-Guddu, Warsak-Nowshera; 63 at Balloki-Sidhnai). 2026 is no denser than 2022 in Jun-Oct (`table1_passes_per_reach_year.csv`).
- **Revisit gaps:** the median gap is 4 days and no gap exceeds 12 days (`table2_revisit_gaps_by_year.csv`). That counts every pass, even one that sees a sliver of the strip. For full-coverage passes only, the 90th percentile is 11-12 days and the largest gap 24-48 days (`table2c_...csv`).

![Coverage and flags](fig2_coverage_and_flags.png)

- **Coverage:** median `covered_fraction` is 0.98 but the lower quarter is below 0.48. 41% of passes carry `partial_coverage`. It is above 70% at Sukkur-Kotri (76%), Trimmu-Panjnad (74%) and Islam-Panjnad (79%), and 0% at Marala-Khanki, Mangla-Rasul, Panjnad-Guddu and Tarbela-Ghazi Barotha, which always lie inside one track (`table3_quality_by_reach.csv`). Flood area is measured only on the covered part, so partial passes under-count.
- **Threshold fallback** (Otsu result implausible, -16 dB used): 6.4% of passes; 25% at Qadirabad-Trimmu, 21% at Balloki-Sidhnai, 17% at Islam-Panjnad, 13% at Tarbela-Ghazi Barotha (a narrow gorge reach), and under 1% at 5 reaches.
- **Normal (permanent) water** (water minus flood area, full-coverage passes): fairly stable, coefficient of variation 0.07-0.27 per reach (`table4_...csv`). It drifts down from 2022 to 2026 on the wide reaches (Taunsa-Guddu 311 to 229 km2, Guddu-Sukkur 110 to 85), which is plausible for the very wet 2022 river against the fixed JRC mask, not a sensor change. Balloki-Sidhnai has only 0.4 km2 of normal water.
- **Flood area against season** (`table5_...csv`): the lower Indus rises to a Aug-Sep maximum (Sukkur-Kotri median 1,206 km2 in Aug against 558 in Jun), but many reaches already have their larger area in Jun-Jul. The yearly peak of the 100 reach-years falls in Jun for 25, Jul for 32, Aug for 27, Sep for 13 and Oct for 3. Eastern-river reaches peak in Jun-Jul in 36 of 50 reach-years. Part of "flood area" in Jun-Jul must therefore be something other than flood (snowmelt high flow, irrigated and flooded paddy fields, wet fields).
- **Implausible values** (`table6_implausible_passes.csv`): no impossible values (flood above water, negative, coverage outside 0-1). Nine lone spikes (full-coverage pass above 3 times both neighbours and above 50 km2), seven in the eastern rivers. They were kept, not removed, and none changes a headline number (the three Sulemanki-Islam spikes are in 2022, 409 km2 at most).
- **Reach-specific caution:** Tarbela-Ghazi Barotha reports at most 12-16 km2 of flood, essentially noise. Balloki-Sidhnai shows 100-240 km2 of "flood" with 0.4 km2 of normal river, so the strip is mostly land and the area is probably flooded fields. Mangla-Rasul 2022 (271 km2, 4.4 times the others) has a single pass and is unexplained; it should be looked at on the image.

## 4. 2022 and 2025 against other years

![Sindh](fig3_flood_area_lower_indus_sindh.png)
![Eastern rivers](fig3_flood_area_eastern_rivers_punjab.png)
![Peak ratio](fig4_peak_ratio_2022_2025.png)

Peak flood area (km2, full-coverage passes), selected reaches (all in `table7_...csv`, ratios in `table8_peak_ratio_2022.csv` and `..._2025.csv`):

| Reach | 2022 | 2023 | 2024 | 2025 | 2026 | 2022 date | 2025 date |
|---|---|---|---|---|---|---|---|
| sukkur_kotri | **3,144** | 1,327 | 1,898 | 2,325 | 1,162 | 30 Aug | 19 Sep |
| guddu_sukkur | **1,014** | 544 | 671 | 780 | 494 | 3 Sep | 14 Sep |
| taunsa_guddu | 1,266 | 1,016 | 935 | 1,421 | 1,126 | 25 Aug | 21 Aug |
| marala_khanki | 98 | 127 | 122 | **422** | 128 | 22 Jul | 27 Aug |
| balloki_sidhnai | 242 | 197 | 249 | **578** | 202 | 25 Jun | 1 Sep |
| trimmu_panjnad | 770 | 529 | 552 | **1,183** | 683 | 14 Jun | 14 Sep |
| sulemanki_islam | 409 | 659 | 228 | **874** | 248 | 25 Jun | 9 Sep |
| panjnad_guddu | 49 | 80 | 43 | **268** | 85 | 1 Aug | 14 Sep |

- **2022:** the Sindh reaches (Sukkur-Kotri 1.95, Guddu-Sukkur 1.67 times normal), plus Chashma-Taunsa (1.40), Ghazi Barotha-Jinnah (1.85, Kabul/Indus) and Islam-Panjnad (1.54). The eastern rivers are mostly at or below normal (Marala-Khanki 0.77, Qadirabad-Trimmu 0.76), as expected for a Kabul/Indus and Sindh-rain flood. The rise at Sukkur-Kotri is clear in the time series, but only 5 full-coverage passes fall in 1 Aug - 30 Sep, so the peak area (3,144 km2 on 30 Aug) is probably a low estimate and the date is uncertain by about 12 days.
- **2025:** the eastern rivers and the Panjnad confluence are the outliers (ratios 1.7-4.2 on 7 of the 10 eastern reaches, plus Panjnad-Guddu), peaking mostly in late Aug to mid Sep, matching the Sep 2025 floods. Sindh is above normal (1.44) but below 2022. The Jhelum below Mangla (Mangla-Rasul) is below normal (0.56), as expected for dam-controlled flow.
- **Not understood:** several June peaks in 2022 (Balloki-Sidhnai, Trimmu-Panjnad, Sulemanki-Islam) fall before the monsoon and are probably not flood. Ratios on narrow reaches (under 100 km2) are noisy.

## 5. Flow against flooded area

![Flow vs flood area, GloFAS](fig5_flow_vs_flood_area_glofas_discharge_cfs.png)
![Flow vs flood area, WAPDA](fig5_flow_vs_flood_area_wapda_outflow_cfs.png)
![RMSE, GloFAS driver](fig6_model_rmse_glofas_discharge_cfs.png)
![RMSE, WAPDA driver](fig6_model_rmse_wapda_outflow_cfs.png)

Median over reaches of the leave-one-year-out scores (per reach in `table10_flow_model_scores.csv`, per held-out year in `table11_...csv`; lower RMSE is better):

| Driver | Model | RMSE (km2) | MAE (km2) | R2 |
|---|---|---|---|---|
| GloFAS (20 reaches) | log-log line | 62.2 | 39.2 | -0.02 |
| | isotonic | 63.2 | 41.1 | 0.00 |
| | day-of-year mean | 64.2 | 39.3 | 0.03 |
| | last pass held | 60.9 | 36.7 | -0.02 |
| WAPDA outflow (7 reaches) | log-log line | 12.4 | 8.5 | 0.04 |
| | isotonic | 12.6 | 8.9 | 0.00 |
| | day-of-year mean | 12.8 | 8.4 | 0.10 |
| | last pass held | 13.8 | 8.7 | -0.19 |

- GloFAS driver: log-log or isotonic beats the day-of-year mean (RMSE) in 7 and 8 of 20 reaches. The best are Khanki-Qadirabad, Islam-Panjnad and Sulemanki-Islam. They are worst at Rasul-Trimmu (RMSE 201-209 against 129) and Guddu-Sukkur. The rank correlation of flow and flood area is high only on the main Indus (0.5-0.7 at Chashma-Taunsa, Jinnah-Chashma, Guddu-Sukkur, Sukkur-Kotri, Taunsa-Guddu) and near zero or negative on Balloki-Sidhnai, Nowshera-Jinnah, Trimmu-Panjnad, Islam-Panjnad.
- WAPDA driver: the clear gain is **Chashma-Taunsa** (RMSE 65 against 89; R2 0.71 against 0.46) and Jinnah-Chashma (29 against 34, log-log). Elsewhere no clear difference, and negative or no relation at Mangla-Rasul and Nowshera-Jinnah (dam-controlled or tiny areas).
- In the held-out years, the models beat the day-of-year mean in 43% (GloFAS) and 43-54% (WAPDA) of reach-year folds. For the 2022 fold the GloFAS models are worse than the day-of-year mean (median RMSE 52-53 against 43), and in 2025 slightly better (82-89 against 86). GloFAS misses the flood peaks of both years (E0 report), and the curves cannot go above the largest flow seen in training, so this cannot support flood-extent prediction.
- Held-out scores are over 5 seasons per reach with 25-240 passes after pairing, so a difference of a few km2 between models is not meaningful. No significance test was run.

## 6. What the product can and cannot support

| Use | Verdict |
|---|---|
| Forecast input (1-3 days ahead) | **No.** Known at least 3 days after the pass, 4-day median gap (full coverage 10-day typical wait, up to 24 days), and holding the last pass is no better than a seasonal average |
| Mapping where water spread after the event | **Yes**, with the cautions below. The 2022 Sindh and 2025 eastern-river floods are visible |
| Validation of Darya's flow and risk outputs (is a reach wet when we say high?) | **Yes, as a coarse check** at reach scale on the large reaches (Sukkur-Kotri, Guddu-Sukkur, Taunsa-Guddu, Trimmu-Panjnad, Marala-Khanki) |
| Flow-to-flood-area model | **Not yet.** Needs measured flow in the flood reaches and a flood-peak sample (only 2 floods) |
| Exact flood areas in km2 | **No.** Peaks are low (revisit and partial coverage), June-July areas include non-flood water, and nothing was checked against labels |

## 7. What this means next

1. The accuracy question is open. Before using the km2 values, label a few tiles (Dadu/Manchar, Jacobabad/Larkana/Shikarpur, one Punjab reach) and compare with Copernicus GFM. This needs a decision on data access.
2. Report peaks as "at least X km2, seen on date D". Consider scaling by `covered_fraction` or using only full-coverage passes (as here) in any downstream product.
3. Add a cropland and wet-field mask or a HAND mask to cut the June-July false flood area, and review the 9 lone spikes and Mangla-Rasul 2022 on the image.
4. For the future flow-to-area model: use measured flow in the Punjab and Sindh reaches (E0 found no WAPDA flow there), and pair floods on the reach's own travel time rather than the same day.
5. Data problems: 2026 shows the same 4-day pass density as 2022 (the 6-day repeat claim in `docs/DATA.md` is not visible in Jun-Oct 2026), `data_availability.csv` (72 h) is an untested assumption, and the long table keeps 4,237 of the 4,245 database rows (one pass per reach and day).
