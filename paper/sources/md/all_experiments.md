<!-- Converted from all_experiments.docx. The original .docx is in ../docx/. -->

# Darya: every experiment so far, in simple terms

Written 16 December 2026 from the committed results on the experiment branches. Darya is a research prototype and decision-support tool. Nothing here is an official flood warning.

# The short version

- **Main limit: data.**  For most of this work we had measured flow (WAPDA) at only 6 of 21 river points, from July 2022. Only 5 days in that record reached the High flood category.

- **A simple model is hard to beat.**  A linear model ("ridge") on the last 3 days of flows beat or tied almost every bigger idea: neural networks, graph networks, physics models, rain, snow, satellite and global flood models.

- **One improvement, now only partly trusted.**  Kernel ridge (a curved version of ridge) beat it at Chashma and Tarbela on four years. On the newer FFC data, Chashma still holds (smaller gain) but Tarbela does not.

- **Useful for the product.**  Filling in a missing gauge before forecasting, adjusting the uncertainty ranges as new days arrive, probabilities instead of yes/no, and alerts that switch off later than they switch on.

- **The new FFC data changes some answers.**  With 19 gauged points, a trained model now beats raw GloFAS at places with no gauge, and an earlier near-perfect result turned out to be flattering.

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
| Model contest (20+ models) | Same-day rain at other stations: nearest, distance-weighted, kriging, tree, neural and graph models | Rain (mm) at the hidden station | Worked. Best neural model RMSE 5.73 mm; simple kriging and distance weighting 5.80-5.83; copying the nearest gauge 6.88. Fewer gauges hurts a lot. |
| X1 Best possible score | Pairs of gauges very close together | A ceiling for any method | Finding. Ceiling about r = 0.96, best model about 0.69. The gap is from too few gauges, not the model. |
| X1b and X8 Better kriging | Kriging with two rain scales (storm and weather system), chosen automatically | Rain estimate | Worked. Small but real gain (about 0.05-0.07 mm), ties the best neural model with no training. Not for very sparse networks. |
| X2 Where to add gauges | Different placement rules, tested on held-out gauges | Suggested sites | Partly. Barely better than random. Suggested areas: Waziristan-Kurram-Zhob, Balochistan, Thar/Cholistan. |
| X4 Date errors | Each station against its neighbours | Check for readings booked on the wrong day | Finding. None. 89 of 91 stations line up on the same day. |
| X5 Value of the 2011 new gauges | Skill before and after about 50 gauges were added | Gain from expansion | Finding. Error at the old stations fell from 5.49 to 5.24 mm. |
| X6 Honest rain ranges | Kriging estimate plus calibration | 80% range around each estimate | Partly. Separate calibration by rain size raises coverage on wet days from 32% to 64% and heavy days from 20% to 48%. Still below 80%. |
| X7 Chance of heavy rain | Kriging estimate turned into a probability | Chance of 20 mm or 50 mm | Worked. Reliable probabilities (skill 0.33 at 20 mm). A fancier method (indicator kriging) added nothing. |
| X9 Wrong coordinates | Rain similarity between stations | Estimated station location | Did not work. Cannot pin a station closer than about 50 km. |
| X11 Indus stations only | Contest re-scored on 97 Indus-basin stations | New ranking | Finding. Same top three; the kriging gain still holds. |
| X12 Combining models | Average or weighted mix of the best rain models | Combined estimate | Partly. About 1% better than the best single model. |
| X13 Repeat on other splits | X6, X7 and kriging over 5 ways of hiding stations | Stability check | Partly. X6 and X7 are stable. The kriging gain is clear in most splits, not all. |

# 6. River and satellite virtual gauges (WAPDA 6-gauge version)

Re-run later with FFC data: see section 8.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| B1 Gauge goes dark | Other gauges, GloFAS, rain, weather; the station's other years | Inflow at the dark station | Worked. Neural net NSE 0.94, against 0.50 for raw GloFAS. |
| B2 No gauge at all | A GloFAS correction learned from the other 5 stations | Inflow at a new station | Did not work. Nothing beat raw GloFAS (0.50). |
| B3 Guess a point from neighbours | GloFAS values at neighbouring points | GloFAS value at a hidden point | Partly. NSE 0.96-0.98, but checked against GloFAS itself, not real flow. |
| X10 Gap filling vs textbook methods | B1 against two standard hydrology methods, 5 repeats | Filled inflow | Worked. Neural net 0.95, textbook methods 0.64-0.69. |
| X3 Satellite as a flow gauge | Sentinel-1 water area, with and without GloFAS | Estimated flow | Partly. Works on wide braided reaches (below Jinnah and Chashma, NSE up to 0.64-0.74). Useless in narrow channels and dam lakes. |

# 7. Warnings: turning a forecast into an alert (W1 to W3)

"Alert" means a note to analysts using Darya, never a public warning. Uses the official FFD flood limits.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| W1 Alert rules | Simple flow forecast with probabilities, 5 sites, 2022-2026 | When to switch an alert on and off | Worked. Probabilities beat a single number. Switching off at half the switch-on level warned 85% of floods with 15% false alarms (plain rule: 79% and 32%). |
| W2 GloFAS where there is no sensor | GloFAS flow against observed floods | Flood flags | Partly. Caught 31% of flood events raw, 46% with limits adjusted to GloFAS's own scale. Caught no Medium-level days. A "watch" signal only. |
| W3 Add satellite rain to alerts | W1 forecaster plus IMERG rain | Flood chances | Partly. Better probabilities and more floods warned, but jumpier alerts with more false alarms. |

# 8. Re-run with the new FFC data (19 points)

FFC data covers July to October only, so these scores are not directly comparable with the WAPDA ones.

| Experiment | What went in | What came out | What we gained |
|---|---|---|---|
| B1 again: gauge goes dark | 19 gauged points, GloFAS, rain, weather | Flow at the dark station | Worked. Neural net 0.75, raw GloFAS -0.10. Good (above 0.6) at 16 of 19 points; fails at Sulemanki, weak at Kotri. |
| B2 again: no gauge at all | Correction learned from 18 other points | Flow at a new station | Worked. This reverses the old result. 0.45 against -0.10 for raw GloFAS. Still poor at Tarbela and Mangla. |
| B3 again: guess from neighbours | Measured flow at neighbouring points | Flow at a hidden point | Finding. Only 0.41-0.49 on real flow; a simple catchment-size ratio is best. The old 0.98 was flattering. |
| X3 again: satellite gauge | Sentinel-1 area on 17 reaches, 2022-2023 | Estimated flow | Partly. Median NSE 0.28; better than GloFAS alone on 7 reaches, worse on 1. Works on open barrage reaches, not below dams. |
| R5F: kernel ridge on FFC | FFC flows only, 9 flood seasons, leads 1, 3, 7 | Kernel ridge against ridge | Partly. Chashma lead 1 holds (+0.07, 8 of 9 seasons). Tarbela gain does not hold (-0.08, -0.13). Helps 1-3 days ahead at some barrages, hurts at 7 days. |

# What we gained overall

- **A forecaster to build with:**  ridge as the default, fill-first for missing gauges, self-adjusting uncertainty ranges.

- **Kernel ridge as a second option:**  use for Chashma next-day; treat the Tarbela gain as unconfirmed; do not use at Mangla.

- **An alert design:**  show probabilities, and switch alerts off at a lower level than they switch on.

- **Virtual gauges:**  rain estimates with heavy-rain chances, and flow estimates for broken or missing gauges.

- **An honest testing method:**  fixed data, pass marks written first, train on the past only, fake-input controls.

- **Clear next needs:**  more measured flow and more rain gauges matter more than fancier models.

# Still open or not tested

- No result for High flood category or above: there are too few such days.

- When WAPDA really publishes its sheet is assumed (08:00 PKT next day), not verified. The same applies to FFC readings being available a day later.

- Not run: IMERG Early, recent PMD data, training on other countries' river datasets, hand-checked flood maps.

- The WAPDA back-fill has not been loaded into the database, so the WAPDA results still use 6 points.

- Another session is running new experiments now. Their results are not in this document.

# Where to find the details

| Results | Git branch | Folder |
|---|---|---|
| E, N, S, R experiments | experiments | apps/backend/experiments/reports/<ID>/REPORT.md |
| Rain and flow virtual gauges | feat/virtual-sensor-experiments | experiments/virtual_sensors/ |
| X and W experiments | feat/novel-methods-experiments (latest part only on this computer) | experiments/novel_methods/ |
| FFC re-run | exp/new-nodes-rerun (only on this computer) | experiments/FFC_RERUN.md and reports/R5F/ |
