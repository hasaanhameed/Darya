<!-- Converted from talking_points.docx. The original .docx is in ../docx/. -->

# Darya: talking points

# Opening (read this first)

Darya is a research prototype: a digital twin of the Indus river system. It takes river, rain and satellite data, forecasts river flow a few days ahead, and explains the risk. It is a support tool, not an official flood warning.

We tested many ideas honestly. Some worked and some did not. Today I will start with what worked.

One thing before the numbers. Our baseline is called persistence: it just says tomorrow's flow will be the same as the last flow we know. It is a yardstick that researchers use. It is not the official forecast. We never compared Darya with the Flood Forecasting Division's forecasts. So we say we beat the standard baseline, and nothing more.

When I say "skill", 0 means the same as that baseline, and higher is better. Some other scores below run up to 1, where 1 is perfect.

# Forecasting the river

**1. A simple model already beats the baseline on the main river.** 
The number: Skill about 0.4 on the main stem (Jinnah, Chashma).
Why it matters: It is cheap, fast and easy to explain.

**2. Upstream gauges are where the skill comes from.** 
The number: In the 19-gauge test, the middle skill rose from +0.14 at 1 day to +0.28 at 5 days.
Why it matters: Knowing the river network pays off.

**3. We forecast the big downstream barrages well when the river is rising.** 
The number: Two days ahead: Guddu +0.55, Sukkur +0.53, Kotri +0.34.
Why it matters: Rising days are the days that matter for preparation. This is our strongest result.

**4. At Guddu and Sukkur the skill lasts.** 
The number: +0.4 to +0.7 out to 5 days ahead.
Why it matters: It gives more time to plan.

**5. Upstream data helps at many points.** 
The number: 7 of 13 gauges improved clearly. Ridge beat the baseline at 13 of 19 gauges 1 day ahead and 16 of 19 at 3 days.
Why it matters: The gain is not just at one lucky place.

**6. The global model GloFAS adds a modest extra gain.** 
The number: 10 of 18 gauges, 3 days ahead. Islam +0.28, Panjnad +0.20.
Why it matters: A free input helps. It is an upper limit, because we used GloFAS's rebuilt history, not its old forecasts.

**7. A curved model (kernel ridge) helps at Chashma for the next day.** 
The number: +0.14 to +0.36 on WAPDA years, +0.07 on FFC data in 8 of 9 seasons.
Why it matters: It held up on different data. Its Tarbela gain did not, so we do not claim that one.

**8. Putting more weight on high flows helps in a big flood year.** 
The number: Skill 0.45 to 0.52 in 2022.
Why it matters: Floods are what we care about.

# Working when data is missing

**9. If a gauge stops reporting, we estimate it first and then forecast.** 
The number: With one gauge lost, skill stays 0.30 to 0.42. Without this step, Chashma drops to -0.19.
Why it matters: Sensors fail, often during floods.

**10. We can fill in a dark WAPDA gauge very accurately.** 
The number: Score 0.946 out of 1, against 0.64 to 0.69 for textbook methods.
Why it matters: A broken feed does not leave a hole.

**11. It still works on the wider 19-gauge data.** 
The number: 0.75, against -0.10 for raw GloFAS. Good at 16 of 19 points.
Why it matters: It is not only a six-gauge result.

**12. With more gauges, we can now estimate flow where there was never a gauge.** 
The number: 0.45 against -0.10 for raw GloFAS.
Why it matters: Our earlier six-gauge test could not do this.

**13. We replayed the whole system day by day.** 
The number: About 10% better than a fair baseline.
Why it matters: The parts work together, not just one by one.

**14. Feeding in fresh observations corrects a model quickly.** 
The number: About 90% of the error removed on day 1, fading over 2 to 4 days.
Why it matters: This is the point of a digital twin.

# Alerts and uncertainty

**15. Probabilities make better alerts than a single number. An alert here is a note to analysts, not a public warning.** 
The number: 85% of 66 flood events caught, 2.4 days ahead on average, 15% false alarms. The plain rule got 79% and 32%.
Why it matters: More floods caught and fewer false alarms.

**16. Switching an alert off later than we switch it on stops flickering.** 
The number: 40% less on-off switching.
Why it matters: People can trust a steady signal.

**17. Satellite rain makes the flood chances better.** 
The number: Score 0.72 to 0.75 at 1 day, 0.60 to 0.64 at 2 days; 51 events caught instead of 47.
Why it matters: It adds information, though alerts also became jumpier.

**18. Ranges that adjust as new days arrive are more honest.** 
The number: On high-flow days, coverage rose from 61-64% to 70-74%.
Why it matters: We can say how sure we are. It is still below the 80% target.

**19. In the benchmark, the 80% ranges are right over all days.** 
The number: About 80%. On flood days 64% to 74%.
Why it matters: Good on normal days, and we know exactly where it falls short.

**20. When our forecast does warn of a flood start, it is usually right.** 
The number: 154 warnings, only 42 false (27%).
Why it matters: It is cautious, not noisy. It still misses most starts.

# Rain where there is no gauge

**21. We can estimate daily rain at a place without a gauge.** 
The number: Typical error 5.73 mm, against 6.88 mm for copying the nearest gauge.
Why it matters: It fills gaps between stations.

**22. A simple method (kriging) is as good as heavy AI models.** 
The number: A two-scale version gains 0.05 to 0.07 mm with no training and ties the best neural model.
Why it matters: Cheaper and easier to explain.

**23. Mixing models gives our best rain score.** 
The number: 5.67 mm.
Why it matters: A small free improvement.

**24. We can give the chance of heavy rain.** 
The number: Reliable probabilities, skill 0.33 for 20 mm.
Why it matters: Heavy rain is what causes trouble.

**25. Our rain results hold up when tested other ways.** 
The number: Kriging won in all 5 random splits; on Indus gauges only, ranking match 0.994.
Why it matters: It is not luck.

**26. We measured the best score any method could reach.** 
The number: About 0.96 possible, about 0.69 reached.
Why it matters: The limit is the number of gauges, so we know what to ask for.

**27. The extra gauges added in 2011 really helped.** 
The number: Error at old stations fell from 5.49 to 5.24 mm.
Why it matters: Evidence that new gauges are worth it.

**28. The station dates line up.** 
The number: 89 of 91 stations on the same day.
Why it matters: A basic data check passed.

# Satellite

**29. Radar satellites show water area that tracks flooding on some reaches.** 
The number: Score 0.97 on Marala-Khanki and 0.93 on Khanki-Qadirabad (1 is perfect).
Why it matters: A view of the river that needs no gauge. Overall the test missed its mark by one reach.

**30. Satellite water area can act as a rough flow gauge on wide river sections.** 
The number: Up to 0.64 to 0.74 below Jinnah and Chashma.
Why it matters: Useful where there are open, braided channels.

**31. Satellite images show the 2022 and 2025 flood patterns.** 
The number: 20 river reaches.
Why it matters: Good for maps, not yet for forecasts.

# How we worked (also a strength)

**32. We wrote the pass mark before running each test.** 
The number: Used from the third round on, and for all 8 benchmark questions.
Why it matters: We could not move the goalposts.

**33. We checked how much training on later years flatters the results, and used fake inputs as a control.** 
The number: Training on past years only, main-stem skill is 0.23, not 0.36.
Why it matters: We caught our own optimism. Some other tests, including the benchmark, do train on later years.

**34. We built a repeatable 19-gauge flood-season benchmark.** 
The number: 8 questions: 3 passed, 5 failed.
Why it matters: Others can test new ideas against it.

**35. Some things here are new for this system.** 
The number: A two-scale rain method, a satellite flow estimate per reach, rain ranges, and tests of where to add gauges.
Why it matters: These are research contributions we can write up.

# What didn't work (say this honestly)

- Neural networks and river-map networks did not beat the simple model.

- Snow data, rain forecasts, GloFAS as a starting guide, season patterns and frequent retraining did not pass their tests.

- We cannot predict dam releases a day ahead. Those are operator decisions.

- We cannot yet warn of flood starts well: only 20% caught in the benchmark.

- Ranges on flood days are still too narrow.

- Published flood travel times matched on only 3 of 6 reaches.

- Kernel ridge's gain at Tarbela did not hold on the FFC data.

- Rain where no gauge is near for 50 to 300 km is not tested yet. That work is unfinished.

- We have no result for High floods or bigger. There were too few such days.

# If asked about the data

The scores come from different data sets (WAPDA 6 points; FFC 19 points, July to October), so do not compare them with each other. The benchmark trains on other years, including later ones. FFC values are assumed to be known one day later, which may be optimistic.
