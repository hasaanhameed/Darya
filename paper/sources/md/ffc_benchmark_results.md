<!-- Converted from ffc_benchmark_results.docx. The original .docx is in ../docx/. -->

**Darya: Flood-Season Experiment Results**

Eight experiments on the FFC daily river flows, explained simply

Run on 16 December 2026. Branch exp/ffc-benchmark. Darya is a research support tool, not an official flood warning service.

# 1. What we did, in one paragraph

We collected daily flows from the Federal Flood Commission (FFC) for 19 river gauges and barrages on the Indus and its tributaries, for the flood months (July to October) of nine years: 2014–2018 and 2020–2023. Before running anything we wrote down eight questions (we call them "bets") and the exact number each one had to reach to count as a success. Then we ran them once and recorded the result, pass or fail. Writing the pass mark first stops us from moving the goalposts after we see the numbers.

# 2. How to read the numbers

- **Persistence**  is the simplest possible forecast: "tomorrow's flow will be the same as the last flow we know". It is hard to beat on a big, slow river, so every model is compared with it.

- **Skill (pNSE)**  compares a model's errors with persistence's errors. 0 = as good as persistence. +0.50 = the model's squared error is half of persistence's. Negative = worse than persistence.

- **Fair testing:**  each year is predicted by a model trained only on the other eight years (leave-one-season-out).

- **95% interval:**  the range the score could reasonably fall in. If the whole range is above 0, the gain is real, not luck.

- **No peeking at the future:**  a forecast made on the morning of a day uses only data up to the day before. We assume FFC values become known one day later, like WAPDA's. If FFC publishes later, these scores are a little optimistic.

# 3. Scoreboard: three passed, five failed

| # | Question | Pass mark | What we got | Result |
|---|---|---|---|---|
| 1 | Do upstream gauges improve forecasts? | Clear gain at half the nodes, 2 days ahead | 7 of 13 nodes | PASS |
| 2 | Can we forecast the big downstream barrages on rising days? | Skill +0.20 or more at 3 of 4 barrages | 3 of 4 (Guddu, Sukkur, Kotri) | PASS |
| 3 | Do flood waves travel as fast as the books say? | Within 1 day at 4 of 6 reaches | 3 of 6 | FAIL |
| 4 | Can we warn 2 days before a flood starts? | Catch half the floods, at most half false alarms | Caught 20%; 27% false alarms | FAIL |
| 5 | Does the global model GloFAS help? | Clear gain at half the nodes | 10 of 18 nodes | PASS |
| 6 | Does satellite water area show a flood? | Score (AUC) 0.75 at half the reaches | 6 of 13 (missed by one) | FAIL |
| 7 | Can we predict dam releases a day ahead? | Skill +0.10 at 2 of 3 dams | 0 of 3 | FAIL |
| 8 | Are our uncertainty ranges honest on flood days? | 75–85% of flood days inside an 80% range | Best 74% (1 day), 69% (2 days) | FAIL |

# 4. Each experiment explained

## Experiment 1: a 19-gauge forecasting leaderboard

Question: if a model can see the flow at the gauges upstream, does it forecast better than a model that only sees the gauge's own past?

We compared four methods at every gauge, 1, 2, 3 and 5 days ahead: the long-term average for that date (climatology), a smooth non-linear model (kernel ridge), and a simple linear model (ridge) with and without upstream gauges.

![](media/ffc_benchmark_results/image01.png)

Figure 1. Median skill of the two ridge models across all 19 gauges.

- Ridge with upstream gauges is the best method at every lead time: median skill +0.14 (1 day) rising to +0.28 (5 days).

- It beats persistence at 13 of 19 gauges 1 day ahead and 16 of 19 gauges 3 days ahead.

- Biggest gains from upstream data: Sukkur (+0.62 extra skill), Islam (+0.90) and Guddu (+0.39).

- The long-term average and the kernel ridge model were worse than persistence almost everywhere.

- Honest caveat: at Taunsa, Trimmu and Rasul the upstream data made things worse.

**Result: PASS (7 of 13 gauges that have an upstream gauge improved clearly; the mark was 7).**

## Experiment 2: the big downstream barrages

Question: when the river is rising at Taunsa, Guddu, Sukkur and Kotri, can we forecast it 2 days ahead using gauges up to two steps upstream? Rising days are the days that matter most for flood preparation.

![](media/ffc_benchmark_results/image02.png)

Figure 2. Skill on rising-flow days, 2 days ahead. Teal = passed the mark.

- Guddu +0.55 and Sukkur +0.53: the model removes about half of persistence's squared error on rising days.

- Kotri +0.34 passes. Taunsa +0.21 reaches the number but its interval goes below 0, so it does not count.

- Guddu and Sukkur still have skill of +0.4 to +0.7 five days ahead. This is the strongest result of the study.

**Result: PASS (3 of 4 barrages).**

## Experiment 3: how fast do flood waves travel?

Question: does the delay we see in the data match the published travel times between barrages? We checked how many days later a change upstream shows up downstream.

| Reach | Published (days) | Found in data (days) | Match? |
|---|---|---|---|
| Tarbela → Jinnah | 3 | 1 | No |
| Jinnah → Chashma | 0.5 | 1 | Yes |
| Chashma → Taunsa | 2.5 | 2 | Yes |
| Taunsa → Guddu | 4 | 2 | No |
| Guddu → Sukkur | 1 | 1 | Yes |
| Sukkur → Kotri | 3 | 6 | No |

Waves arrive faster than published in the upper river and slower towards Kotri. Daily data cannot show half days.

**Result: FAIL (3 of 6; the mark was 4).**

## Experiment 4: early warning of flood onset

Question: two days before a gauge first crosses the FFC "Low flood" level, does our forecast cross it too?

- There were 316 flood starts across all gauges and years. The forecast caught 64 of them (20%).

- It raised 154 new warnings, and 42 of those were false alarms (27%). So when it warns, it is usually right.

- The problem is that it is too cautious: it rarely predicts a sudden jump over the line.

**Result: FAIL (hit rate 20%, needed 50%).**

## Experiment 5: does the global flood model GloFAS help?

Question: if we add GloFAS (a global river model) values up to yesterday as extra inputs, does our 3-day forecast improve? We also tried an unrealistic "cheating" version that sees GloFAS for the target day, to see the most it could give.

- Realistic GloFAS input clearly helped at 10 of 18 gauges (years 2015–2023, as GloFAS data starts in 2015).

- Largest gains: Islam +0.28, Panjnad +0.20, Nowshera +0.12, Chashma +0.10, Tarbela +0.08.

- The cheating version was not much better, so the realistic version already captures most of the benefit.

- Caveat: we used GloFAS historical reconstructions, not its archived forecasts, so the real gain may be smaller.

**Result: PASS (10 of 18 gauges).**

## Experiment 6: can satellite radar see the flood?

Question: Sentinel-1 radar measures the water area on each river reach. Is the area larger on days when the downstream gauge is in flood? We scored this with AUC (0.5 = coin toss, 1.0 = perfect).

- Raw water area reached 0.75 at 6 of 13 reaches (median 0.75). Best: Marala–Khanki 0.97, Khanki–Qadirabad 0.93.

- When we correct for satellite images that cover only part of a reach, 11 of 13 reaches reach 0.75. So partial images, not the radar itself, cause most of the misses.

- Six reaches had no flood days in 2022–2023 and could not be scored.

**Result: FAIL by one reach on the main score (6 of 13; the mark was 7).**

## Experiment 7: predicting dam releases

Question: can we predict tomorrow's water release from Tarbela, Mangla and Chashma from their inflow, level and past releases?

- One day ahead, no dam beat persistence by the mark: Tarbela +0.04, Mangla −0.12, Chashma −0.21.

- Tarbela improves further ahead: +0.11 at 2 days and +0.18 at 3 days (both real gains).

- Releases are decisions made by operators. River data alone cannot predict a decision a day ahead.

**Result: FAIL (0 of 3).**

## Experiment 8: honest uncertainty ranges

Question: when we give an 80% range ("the flow will be between A and B"), does the real flow land inside it about 80% of the time on flood days? Earlier Darya ranges only did so 55–62% of the time.

| Days ahead | Method | All days | Flood days | Width vs plain |
|---|---|---|---|---|
| 1 | Plain range from past errors | 80% | 70% | 1.00× |
| 1 | Separate ranges for flood and normal flow | 79% | 74% | 1.12× |
| 1 | Self-adjusting (adaptive conformal) | 80% | 72% | 1.06× |
| 2 | Plain range from past errors | 79% | 64% | 1.00× |
| 2 | Separate ranges for flood and normal flow | 79% | 69% | 1.28× |
| 2 | Self-adjusting (adaptive conformal) | 81% | 68% | 1.17× |

- All methods are honest over all days (about 80%).

- On flood days the better methods raise coverage by 4–5 points, up from the earlier 55–62%, but still below the 75% mark.

**Result: FAIL (best 74% one day ahead, needed 75%).**

# 5. What improved, and what is still open

**Improvements we can show:**

- A new 19-gauge Indus flood-season benchmark with a fair, repeatable leaderboard (before, we had 6 gauges).

- Upstream gauges turn persistence-level forecasts into real skill on the lower Indus: Guddu and Sukkur +0.5 to +0.7.

- GloFAS gives a modest but real extra gain at about half of the gauges.

- Flood-day uncertainty coverage rose from 55–62% (earlier work) to 69–74%.

- Satellite water area separates flood days from normal days well where the images cover the whole reach.

**Still open (honest failures):**

- Flood-onset warning is too cautious (20% caught). Next: train a model specifically on threshold crossings.

- Dam releases need operator schedules, not just flows.

- Flood-day ranges are still a little too narrow. Next: let the range grow with the forecast rise.

- Published travel times do not match daily data on three reaches. Next: check with hourly data where available.

Everything is reproducible: the plan with pass marks, the code and all result tables are in experiments/ffc_benchmark/ on branch exp/ffc-benchmark (PLAN.md, REPORT.md, results/).
