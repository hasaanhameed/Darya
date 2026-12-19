<!-- Converted from all_experiments_merged.docx. The original .docx is in ../docx/. -->

# Darya: every experiment so far, in simple terms

Written 16 December 2026 from the results on the experiment branches, including the FFC flood-season benchmark run that day. Anything that exists only in uncommitted files on Ali's computer is marked [UNCOMMITTED]. Darya is a research prototype and decision-support tool. Nothing here is an official flood warning.

# The short version

- **Main limit: data.**  For most of this work we had measured flow (WAPDA) at only 6 of 21 river points, from July 2022. Only 5 days in that record reached the High flood category.

- **A simple model is hard to beat.**  A linear model ("ridge") on the last 3 days of flows beat or tied almost every bigger idea: neural networks, graph networks, physics models, rain, snow, satellite and global flood models.

- **One improvement, now only partly trusted.**  Kernel ridge (a curved version of ridge) beat it at Chashma and Tarbela on four years. On the newer FFC data, Chashma still holds (smaller gain) but Tarbela does not.

- **Useful for the product.**  Filling in a missing gauge before forecasting, adjusting the uncertainty ranges as new days arrive, probabilities instead of yes/no, and alerts that switch off later than they switch on.

- **The new FFC data changes some answers.**  With 19 gauged points, a trained model now beats raw GloFAS at places with no gauge, and an earlier near-perfect result turned out to be flattering.

- **FFC benchmark: 3 passed, 5 failed.**  Upstream gauges help, most at Guddu, Sukkur and Kotri, and GloFAS adds a modest gain. Flood-onset warnings, dam releases and flood-day ranges are still not solved.

# How to read the numbers

| Word | Meaning |
|---|---|
| Gauge | A place where rain or river flow is actually measured. |
| Lead | How many days ahead we forecast. Lead 1 is the first forecast day. |
| Persistence | The lazy forecast: "same flow as yesterday". Every model has to beat it. |
| Skill (persistence-NSE) | 0 = no better than the lazy forecast. 1 = perfect. Negative = worse than lazy. |
| NSE, KGE | Quality scores for estimates and simulations. 1 = perfect. Near 0 or below = poor. |
| RMSE | Typical size of the error. Lower is better. |
| Main stem | The Indus points below Tarbela (Jinnah, Chashma). |
| cfs | Cubic feet per second (cusecs), the unit of river flow. |

# Data we used

| Source | What it is | Coverage used |
|---|---|---|
| WAPDA daily sheets | Measured dam and barrage inflow, outflow and level | 6 points, July 2022 to October 2026 |
| FFC annual reports | Measured daily flows, July to October only | 19 points, 2014-2018 and 2020-2023 |
| PMD rain gauges | Measured daily rainfall | About 120 stations, 1981-2015 |
| GloFAS | A global computer model of river flow (not a measurement) | All 21 points, 2015 onwards |
| IMERG | Satellite rainfall estimate | All 21 points, 2015 onwards |
| Sentinel-1 | Satellite radar, gives water-covered area | River reaches, 2022 onwards |
| ERA5 / ECMWF | Past weather and past rain forecasts | ERA5 from 2000, rain forecasts from 2024 |

# 1. First round: building the forecaster (E0 to E11, EO-1)

Forecasting 1 to 3 days ahead at the WAPDA points. Test years: mainly 2022 and 2025.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| E0 Data check | WAPDA, GloFAS, IMERG | A frozen dataset that never uses future information | Finding. Only 6 of 21 points are measured. GloFAS badly misses big floods (Qadirabad 2025: about 150k cfs against a real 1,078k). |
| E1 Simple models | Last 3 days of flows at the site and upstream, dam level, time of year | Flow 1-3 days ahead | Worked. Ridge gains about 0.4 on the main stem, 0.03-0.2 at dams. LightGBM, trend, calendar average and classic river routing did not beat it. Fails at Mangla 2025, where releases were held flat. |
| E2 Neural networks | Last 30 days of flows, level, GloFAS and rain | Flow 1-3 days ahead | Did not work. A network alone scores about 0.1 (ridge 0.4). Ridge plus a network only ties ridge. Too little data. |
| E3 River-map (graph) networks | Same, plus who is upstream of whom | Flow 1-3 days ahead | Did not work. A reversed or random river map did just as well as the real one. |
| E4 Adding rain and satellite | Ridge or network plus IMERG rain, GloFAS, Sentinel-1 | Flow 1-3 days ahead | Partly. Past rain adds only 0.02-0.05 on the main stem. Knowing future rain perfectly would add 0.04-0.14, which is an upper limit, not a real result. |
| E5 Missing gauges | Forecaster with some upstream gauges switched off | Flow forecast despite the gap | Worked. Plain ridge collapses (Chashma 0.45 to -0.19). Estimating the missing gauge first ("fill-first") keeps 0.30-0.42 with one gauge lost. |
| E6 Uncertainty ranges | Neural forecast with probabilities, then self-adjusting ranges | 80% and 95% ranges, chance of each flood category | Partly. The self-adjusting version is best, but on high-flow days an 80% range still catches only 70-74% (61-64% before). |
| E7 Twin corrected by observations | A model run without gauges, then nudged with recent errors | Corrected flow and how fast the benefit fades | Partly. Observations remove about 90% of the error on day 1, fading in 2-4 days. Still worse than ridge. |
| E8 River physics model | Inflows, dam releases, routing between points | Flow at main-stem points | Did not work. 0.26-0.32 against ridge 0.45. But given the true dam releases it matches ridge, so guessing releases is the hard part. |
| E9 Bigger floods than seen | Extra weight on high flows; copied floods made 1.5 to 3 times larger | Forecasts of high flows | Partly. Weighting high flows helps (0.45 to 0.52 in 2022). Tree models cannot predict above what they have seen. |
| E10 Ready-made AI model (Chronos) | Only the point's own past flow, no training | Flow 1-3 days ahead | Did not work. About the same as the lazy forecast. Ridge improves with up to 3 years of data. |
| E11 GloFAS as a forecast | GloFAS flow, raw and corrected | Flow at the gauged points | Did not work. Far worse than the lazy forecast and misses flood peaks, even when given the target day. |
| EO-1 Flood water from satellite | Sentinel-1 passes and river flow | Flooded area on 20 river reaches | Partly. Shows the 2022 and 2025 flood patterns. Passes can miss the peak and flow does not predict the area well. Use for maps, not forecasts. Map accuracy not yet measured. |

# 2. Round 2: testing the system honestly (N2 to N6, N10)

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| N2 Late WAPDA sheet | Same inputs, delayed by 1 or 2 extra days | Skill lost to delay | Finding. A sheet one day late makes the main-stem next-day forecast worse than having timely data and using the lazy forecast. Publication time must be checked. |
| N3 Train on the past only | Models trained only on earlier years | Real-time skill | Finding. Earlier scores were optimistic. Main-stem skill at lead 2 is 0.23, not 0.36. |
| N4 Predicting dam releases | Dam data: will the release change, and by how much? | Dam outflow 1-3 days ahead | Did not work. Ties ridge; a change in release is barely predictable. "Hold the last value" is a safe fallback at Mangla. |
| N5 Wider ranges at high flow | Stored E6 forecasts, range width tied to flow level | New 80% and 95% ranges | Did not work. No improvement. Keep the E6 method. |
| N6 Whole system replay | Ridge + fill-first + self-adjusting ranges, replayed day by day for 2025 and 2026 | Forecasts, ranges, flood-category chances | Worked. About 10% better than a fair lazy forecast. Fill-first rescues Chashma when Tarbela is missing. But 80% ranges catch only 55-62% of flood-level days. |
| N10 Fair test of Chronos | Ridge given the same own-history input as Chronos | Side-by-side scores | Finding. On equal inputs they are the same. Ridge's advantage comes from the upstream gauges. |

# 3. Rounds 3 to 5: adding more information (S1 to S4)

From here on, the pass mark was written down before each run: the idea had to win in both 2025 and 2026. Leads went up to 14 days.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| S1 Snow and melt | Ridge plus ERA5 temperature, snow depth, snowfall, melt | Flow up to 14 days | Did not work. 0 of 6 cases. A fake input (another year's weather) gave the same early-season gain. |
| S2 Rain forecasts | Ridge plus archived ECMWF rain forecasts | Flow 1-3 days | Did not work. 1 of 6, and shuffled rain passed it too. |
| S3 Start from GloFAS | Ridge pre-guided by 7 years of GloFAS behaviour | Flow up to 14 days | Did not work. 0 of 6. GloFAS patterns gave no usable guidance. |
| S4 Seasonal pattern | One column: usual change for that day of year | Flow up to 14 days | Did not work. 0 of 6. A version from gauge data helps Jinnah 14 days ahead, which is a standard method. |

# 4. Round 6: every remaining type of model (R1 to R8)

"Cases" are combinations of river point and lead fixed in advance.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| R1 Weekly retraining | Ridge refitted every 7 days | Flow up to 14 days | Did not work. 0 of 12. Down-weighting old data makes it worse. |
| R2 Average with lazy forecast | Ridge and persistence | Averaged forecast | Did not work. 0 of 12, mostly worse. |
| R3 Correct recent error | Ridge plus its latest known error | Corrected forecast | Did not work. 0 of 12. |
| R4 Learn across points | All 7 flow series trained together | Flow forecasts | Did not work. 1 of 12, and the control passed it too. |
| R5 Curved models | Kernel ridge and "similar past days", same inputs as ridge | Flow up to 14 days | Partly. Missed the pass mark (1 of 12) but kernel ridge was consistently positive on the main stem. |
| R5C Confirming kernel ridge | Kernel ridge on two years not used before (2022, 2024) | Six cases named in advance | Worked. 3 of 6 confirmed. Chashma lead 1 (+0.14 to +0.36), Tarbela outflow lead 3 (+0.05 to +0.15) and lead 7 (+0.13 to +0.35). Unsafe at Mangla. See FFC check in section 8. |
| R6 Full-dam rule | When a dam is nearly full, set outflow = inflow | Dam outflow | Did not work. 0 of 8. The rule is true in the data, but a hard switch adds the inflow forecast's error. |
| R7 Snow and glacier model | ERA5 weather from 2000 in a physics-style catchment model | Simulated and forecast inflow | Did not work. As a forecast it fails. It simulates Tarbela inflow well (KGE 0.84-0.85) but cannot forecast the changes. 0 of 9. |
| R8 Pre-train on GloFAS | Neural network trained on GloFAS, then fine-tuned on gauges | Flow 3, 7, 14 days | Did not work. 0 of 9. Comes close to ridge only in 2026. |

# 5. Rain "virtual gauges": estimating rain where there is no gauge

A virtual gauge estimates what a gauge would read at a place without one. Tested by hiding real PMD stations (train 1981-2009, test 2010-2015).

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| Model contest (20+ models) | Same-day rain at other stations: nearest, distance-weighted, kriging, tree, neural and graph models | Rain (mm) at the hidden station | Worked. Best neural model RMSE 5.73 mm; simple kriging and distance weighting 5.80-5.83; copying the nearest gauge 6.88. Fewer gauges hurts a lot: kriging error is 5.82 with all gauges, 6.12 with half and 7.09 with a quarter. |
| X1 Best possible score | Pairs of gauges very close together | A ceiling for any method | Finding. Ceiling about r = 0.96, best model about 0.69. The gap is from too few gauges, not the model. |
| X1b and X8 Better kriging | Kriging with two rain scales (storm and weather system), chosen automatically | Rain estimate | Worked. Small but real gain (about 0.05-0.07 mm), ties the best neural model with no training. Not for very sparse networks. |
| X2 Where to add gauges | Different placement rules, tested on held-out gauges | Suggested sites | Partly. Barely better than random. Suggested areas: Waziristan-Kurram-Zhob, Balochistan, Thar/Cholistan. |
| X4 Date errors | Each station against its neighbours | Check for readings booked on the wrong day | Finding. None. 89 of 91 stations line up on the same day. |
| X5 Value of the 2011 new gauges | Skill before and after about 50 gauges were added | Gain from expansion | Finding. Error at the old stations fell from 5.49 to 5.24 mm. |
| X6 Honest rain ranges | Kriging estimate plus calibration | 80% range around each estimate | Partly. Separate calibration by rain size raises coverage on wet days from 32% to 64% and heavy days from 20% to 48%. Still below 80%. |
| X7 Chance of heavy rain | Kriging estimate turned into a probability | Chance of 20 mm or 50 mm | Worked. Reliable probabilities (skill 0.33 at 20 mm). A fancier method (indicator kriging) added nothing. |
| X9 Wrong coordinates | Rain similarity between stations | Estimated station location | Did not work. Cannot pin a station closer than about 50 km. |
| X11 Indus stations only | Contest re-scored on 97 Indus-basin stations | New ranking | Finding. Nearly the same ranking (rank correlation 0.994); the kriging gain still holds, slightly larger. |
| X12 Combining models | Average or weighted mix of the best rain models | Combined estimate | Partly. The average of kriging, neural and tree models scores 5.67 mm, the best rain score so far (0.06 mm better than the best single model). With only a quarter of the gauges, neural and tree models lose to kriging by 0.25-0.33 mm. |
| X13 Repeat on other splits | X6, X7 and kriging over 5 ways of hiding stations | Stability check | Partly. X6 and X7 are stable. Automatic kriging wins in all 5 splits (0.02-0.07 mm), clearly in 4. |

# 6. River and satellite virtual gauges (WAPDA 6-gauge version)

Re-run later with FFC data: see section 8.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| B1 Gauge goes dark | Other gauges, GloFAS, rain, weather; the station's other years | Inflow at the dark station | Worked. Neural net NSE 0.94, against 0.50 for raw GloFAS. |
| B2 No gauge at all | A GloFAS correction learned from the other 5 stations | Inflow at a new station | Did not work. Nothing beat raw GloFAS (0.50). |
| B3 Guess a point from neighbours | GloFAS values at neighbouring points | GloFAS value at a hidden point | Partly. NSE 0.96-0.98, but checked against GloFAS itself, not real flow. |
| X10 Gap filling vs textbook methods | B1 against two standard hydrology methods, 5 repeats | Filled inflow | Worked. Neural net NSE 0.946 (0.942-0.948 over 5 repeats); textbook methods 0.694 (donor regression) and 0.640 (MOVE.1). |
| X3 Satellite as a flow gauge | Sentinel-1 water area, with and without GloFAS | Estimated flow | Partly. Works on wide braided reaches (below Jinnah and Chashma, NSE up to 0.64-0.74). Useless in narrow channels and dam lakes. |

# 7. Warnings: turning a forecast into an alert (W1 to W3)

"Alert" means a note to analysts using Darya, never a public warning. Uses the official FFD flood limits.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| W1 Alert rules | Simple flow forecast with probabilities, 5 sites, 2022-2026 | When to switch an alert on and off | Worked. Probabilities beat a single number. Switching off at half the switch-on level warned 85% of 66 flood events, on average 2.4 days ahead, with 15% false alarms (plain rule: 79% and 32%). At 3 days ahead, the usefulness score at a low-cost-of-action setting is 0.69 against 0.40. |
| W2 GloFAS where there is no sensor | GloFAS flow against observed floods | Flood flags | Partly. Caught 31% of flood events raw, 46% with limits adjusted to GloFAS's own scale. Caught no Medium-level days. A "watch" signal only. |
| W3 Add satellite rain to alerts | W1 forecaster plus IMERG rain | Flood chances | Partly. Probability skill rose from 0.72 to 0.75 (1 day) and 0.60 to 0.64 (2 days). Alerts caught 51 of 66 events instead of 47, but false episodes rose from 11 to 25. |

# 8. Re-run with the new FFC data (19 points)

FFC data covers July to October only, so these scores are not directly comparable with the WAPDA ones.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| B1 again: gauge goes dark | 19 gauged points, GloFAS, rain, weather | Flow at the dark station | Worked. Neural net 0.75, raw GloFAS -0.10. Good (above 0.6) at 16 of 19 points; fails at Sulemanki, weak at Kotri. |
| B2 again: no gauge at all | Correction learned from 18 other points | Flow at a new station | Worked. This reverses the old result. 0.45 against -0.10 for raw GloFAS. Still poor at Tarbela and Mangla. |
| B3 again: guess from neighbours | Measured flow at neighbouring points | Flow at a hidden point | Finding. Only 0.41-0.49 on real flow; a simple catchment-size ratio is best. The old 0.98 was flattering. |
| X3 again: satellite gauge | Sentinel-1 area on 17 reaches, 2022-2023 | Estimated flow | Partly. Median NSE 0.28; better than GloFAS alone on 7 reaches, worse on 1. Works on open barrage reaches, not below dams. |
| R5F: kernel ridge on FFC | FFC flows only, 9 flood seasons, leads 1, 3, 7 | Kernel ridge against ridge | Partly. Chashma lead 1 holds (+0.07, 8 of 9 seasons). Tarbela gain does not hold (-0.08, -0.13). Helps 1-3 days ahead at some barrages, hurts at 7 days. |

# 9. FFC flood-season benchmark (8 experiments, 16 December)

Daily FFC flows at 19 gauges and barrages, July to October of 2014-2018 and 2020-2023. Eight questions ("bets") and their pass marks were written down before any model ran. Each year was predicted by a model trained on the other eight, so later years help predict earlier ones. A forecast uses data up to the day before; if FFC publishes later than that, the scores are a little optimistic.

Skill here is 1 minus the model's squared error divided by the lazy forecast's: 0 = same as lazy, +0.50 = half the squared error. A gain counts as clear when its whole 95% range is above 0. AUC: 0.5 = coin toss, 1.0 = perfect.

| # | Question | Pass mark | What we got | Result |
|---|---|---|---|---|
| 1 | Do upstream gauges improve forecasts? | Clear gain at half the nodes, 2 days ahead | 7 of 13 nodes | Passed |
| 2 | Can we forecast the big downstream barrages on rising days? | Skill +0.20 or more at 3 of 4 | 3 of 4 | Passed |
| 3 | Do flood waves travel as fast as published? | Within 1 day at 4 of 6 reaches | 3 of 6 | Failed |
| 4 | Can we warn 2 days before a flood starts? | Catch half, at most half false alarms | Caught 20%; 27% false alarms | Failed |
| 5 | Does the global model GloFAS help? | Clear gain at half the nodes | 10 of 18 nodes | Passed |
| 6 | Does satellite water area show a flood? | AUC 0.75 at half the reaches | 6 of 13 (one short) | Failed |
| 7 | Can we predict dam releases a day ahead? | Skill +0.10 at 2 of 3 dams | 0 of 3 | Failed |
| 8 | Are uncertainty ranges honest on flood days? | 75-85% inside an 80% range | Best 74% (1 day), 69% (2 days) | Failed |

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| F1 19-gauge leaderboard | Each gauge's own past flows, with and without upstream gauges; calendar average, ridge, kernel ridge | Flow 1, 2, 3 and 5 days ahead | Passed. Ridge with upstream gauges is best at every lead (median skill +0.14 at 1 day to +0.28 at 5) and beats the lazy forecast at 13 of 19 gauges 1 day ahead and 16 of 19 at 3 days. Biggest extra gain from upstream (2 days): Islam +0.90, Sukkur +0.62, Guddu +0.39. Worse with upstream data at Taunsa, Trimmu, Rasul. Kernel ridge (smaller tuning grid) and the calendar average were mostly worse than lazy. |
| F2 Big barrages on rising days | Gauges up to two steps upstream, 10 days of past flows | Flow 2 days ahead at Taunsa, Guddu, Sukkur, Kotri | Passed. Guddu +0.55, Sukkur +0.53, Kotri +0.34. Taunsa +0.21 does not count (range goes below 0). Guddu and Sukkur stay at +0.4 to +0.7 out to 5 days, the strongest result of the benchmark. |
| F3 Flood wave travel time | Day-to-day flow changes at pairs of barrages | Delay in days with the best match | Failed. 3 of 6 within a day of published times (see table below). Daily data cannot show half days. |
| F4 Flood onset warning | The 2-day forecast against FFC "Low flood" levels | Warning before a flood starts | Failed. Caught 64 of 316 flood starts (20%). 154 warnings, 42 false (27%). Usually right when it warns, but too cautious. This test needs the single forecast number to cross the line; W1 found probabilities work better. |
| F5 GloFAS as an extra input | Ridge plus GloFAS values up to yesterday, 2015-2023 | Flow 3 days ahead | Passed. Clear gain at 10 of 18 gauges (Islam +0.28, Panjnad +0.20, Nowshera +0.12, Chashma +0.10, Tarbela +0.08). Uses GloFAS reconstructions, not its real past forecasts, so this is an upper limit. |
| F6 Satellite radar sees flood | Sentinel-1 water area per reach, 2022-2023 | Is the downstream gauge in flood? | Failed. AUC 0.75 at 6 of 13 reaches (median 0.75; Marala-Khanki 0.97, Khanki-Qadirabad 0.93). Correcting for part-covered images gives 11 of 13. Six reaches had no flood days. |
| F7 Dam releases a day ahead | The dam's own outflow, inflow and level | Release from Tarbela, Mangla, Chashma | Failed. Tarbela +0.04, Mangla -0.12, Chashma -0.21. Tarbela does gain further ahead (+0.11 at 2 days, +0.18 at 3). Releases are operator decisions. |
| F8 Uncertainty ranges | Three ways of building an 80% range around the ridge forecast | 80% range, 1 and 2 days ahead | Failed. All about 80% over all days, but only 64-74% on flood days (table below). Earlier work got 55-62%, on different data, so not a like-for-like comparison. |

![](media/all_experiments_merged/image01.png)

Figure 1. Median skill of the two ridge models across all 19 gauges.

![](media/all_experiments_merged/image02.png)

Figure 2. Skill on rising-flow days, 2 days ahead. Teal = passed the mark.

## Travel times (F3)

| Reach | Published (days) | Found in data (days) | Match? |
|---|---|---|---|
| Tarbela to Jinnah | 3 | 1 | No |
| Jinnah to Chashma | 0.5 | 1 | Yes |
| Chashma to Taunsa | 2.5 | 2 | Yes |
| Taunsa to Guddu | 4 | 2 | No |
| Guddu to Sukkur | 1 | 1 | Yes |
| Sukkur to Kotri | 3 | 6 | No |

## 80% ranges (F8)

| Days ahead | Method | All days | Flood days | Width vs plain |
|---|---|---|---|---|
| 1 | Plain range from past errors | 80% | 70% | 1.00 |
| 1 | Separate ranges for flood and normal flow | 79% | 74% | 1.12 |
| 1 | Self-adjusting | 80% | 72% | 1.06 |
| 2 | Plain range from past errors | 79% | 64% | 1.00 |
| 2 | Separate ranges for flood and normal flow | 79% | 69% | 1.28 |
| 2 | Self-adjusting | 81% | 68% | 1.17 |

# 10. Work that exists only in uncommitted files

Found on Ali's computer on 16 December. It is not saved in Git, so it could be lost.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| U1 [UNCOMMITTED] Rain where no gauge is near for 50-300 km | PMD gauges with all neighbours inside a chosen distance hidden; ERA5 weather reanalysis | Rain at the hidden station: kriging, ERA5, corrected ERA5, a merge of the two | Not finished. Code and research notes are written, but there are no results. The ERA5 download stopped at 92 of 120 points. |

Also uncommitted (written summaries, not new experiments):

- **[UNCOMMITTED] experiments/novel_methods/README.md:**  the Round 3 summary table of X10-X13 and W1-W3. Those numbers are used above; their result files are committed.

- **[UNCOMMITTED] virtual_sensors_REPORT.md:**  an interim summary of the rain and flow virtual gauges, written before the last runs finished.

- **Darya_Experimentation_Plan.md (uncommitted):**  the plan for the first round. It holds no results.

# What we gained overall

- **A forecaster to build with:**  ridge as the default, fill-first for missing gauges, self-adjusting uncertainty ranges.

- **Kernel ridge as a second option:**  use for Chashma next-day; treat the Tarbela gain as unconfirmed; do not use at Mangla.

- **An alert design:**  show probabilities, and switch alerts off at a lower level than they switch on.

- **Virtual gauges:**  rain estimates with heavy-rain chances, and flow estimates for broken or missing gauges.

- **An honest testing method:**  fixed data, pass marks written first, train on the past only, fake-input controls.

- **A 19-gauge flood-season benchmark:**  a repeatable leaderboard with pass marks, on which upstream gauges give real skill on the lower Indus.

- **Clear next needs:**  more measured flow and more rain gauges matter more than fancier models.

# Still open or not tested

- No result for High flood category or above: there are too few such days.

- When WAPDA really publishes its sheet is assumed (08:00 PKT next day), not verified. The same applies to FFC readings being available a day later.

- Not run: IMERG Early, recent PMD data, training on other countries' river datasets, hand-checked flood maps.

- The WAPDA back-fill has not been loaded into the database, so the WAPDA results still use 6 points.

- Flood-onset warning: try training a model directly on threshold crossings.

- Dam releases: need operator schedules, not just flows.

- Flood-day ranges: still too narrow; try letting the range grow when the forecast rises.

- Travel times on three reaches: check with hourly data where available.

- Finish U1 (rain far from any gauge).

# Where to find the details

| Results | Git branch | Folder |
|---|---|---|
| E, N, S, R experiments | experiments | apps/backend/experiments/reports/<ID>/REPORT.md |
| Rain and flow virtual gauges | feat/virtual-sensor-experiments | experiments/virtual_sensors/ |
| X and W experiments | feat/novel-methods-experiments (latest part only on this computer) | experiments/novel_methods/ |
| FFC re-run | exp/new-nodes-rerun (only on this computer) | experiments/FFC_RERUN.md and reports/R5F/ |
| FFC benchmark | exp/ffc-benchmark (only on this computer) | experiments/ffc_benchmark/ |
| Uncommitted work (U1 and summaries) | feat/novel-methods-experiments working folder | experiments/novel_methods/ |
