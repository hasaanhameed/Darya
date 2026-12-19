<!-- Converted from mid_defence_talking_points_v3.docx. The original .docx is in ../docx/. -->

# Darya mid defence: talking points, experiments and Q&A

Dec 17, 2026 · @Ali

## The story in one minute

Darya is a digital twin of the Indus: a versioned copy of 21 river sites and 20 stretches, fed by 7 data sources, that forecasts flow 1 to 3 days ahead and turns it into flood levels and alerts. Our research question was simple: with the little measured flow Pakistan publishes, which forecasting ideas really add skill?

Say it in this order:

- **The problem.**  Measured flow exists at only 6 of 21 sites, and only from July 2022. Everything else is models or satellites.

- **How we tested.**  58 experiments, each with a pass mark written down before it ran, on a frozen dataset, scored only on data that existed at the time.

- **What won.**  A simple ridge regression beats every complex model. One new model, kernel ridge, beats ridge and is confirmed on four separate years.

- **The second contribution.**  Virtual sensors: we rebuild a dark gauge at NSE 0.94 and keep forecasts alive when Tarbela stops reporting.

- **The system.**  Built on those results: pipelines, database, twin, forecasts, alerts and a dashboard that replays 2022.

- **Where we are.**  52 of 91 functional requirements built, 7 SRS test cases passed or met, 308 automated tests passing.

**How to use this doc.**  Read the talking points the night before. Learn the key terms section well enough to say each in one sentence. The experiments section is your reference if a question goes deep. The Q&A section is what to rehearse out loud.

**Facts to know cold:**  21 sites, 20 stretches, 7 sources, about 866,000 rows, 58 experiments (12 passed, 16 partly, 30 failed), forecast skill 0.14 / 0.19 / 0.22 at days 1 to 3, alerts catch 85% of floods 2.4 days early with 15% false alarms, dark-gauge rebuild NSE 0.94, 91 functional and 45 non-functional requirements, 20 test cases.

## Talking points, slide by slide

Aim for about 12 minutes before the demo: roughly 1 minute per slide, 2 minutes on each experiments slide. The same points are in the deck’s speaker notes.

**1. Title (30 seconds)**

- Darya is a digital twin of the Indus River system for flood monitoring and 1 to 3 day forecasts.

- The map is drawn from our own site coordinates: squares are dams, diamonds are barrages and headworks, the circle is the Nowshera gauge. The thick line is the main Indus from Tarbela to Kotri.

- It is a research prototype, not an official flood warning. Say this once, early.

**3. Architecture (1.5 minutes, after the NDMA slide)**

- Read it left to right: 7 external sources, one collector each, into PostgreSQL with PostGIS.

- Every value keeps its source and the time it arrived. That lets the twin answer “what did we know at 08:00 on any past day”, which is what makes fair testing and replay possible.

- Forecast reads the twin as of the forecast time, fills missing gauges first, and writes forecasts with 80% ranges. Risk turns them into flood levels and alerts.

- The API is the only door: the dashboard never touches the database.

- Dashed boxes (scheduler, scenario engine) are planned.

**2. NDMA, WAPDA and PMD (1 minute, before the architecture slide)**

- We visited NDMA and met Dr. Junaid Aziz Khan, Deputy Manager of the Technical Wing, who has agreed to be Darya’s industrial supervisor on behalf of NDMA. Say what you saw in the operations room and what NDMA needs from a tool like Darya.

- WAPDA and PMD are our data partners: WAPDA gave daily dam and barrage operations for 6 sites from July 2022; PMD gave daily rainfall at 120 stations from 1981 to 2015.

**4. Data (1 minute)**

- Seven sources, about 866,000 rows.

- Point at the Coverage column: measured river flow (WAPDA) only starts in July 2022. That shortage shapes every result that follows.

- Raw files are never edited. Bad values are flagged, not fixed. Re-running a collector adds no duplicates.

- FFC peaks had a scrambled PDF text layer, so we copied them by hand and checked them against WAPDA.

**5. Forecasting (2 minutes)**

- Start with the baseline: “tomorrow’s flow equals today’s”. Every score is measured against it; 0 means no better, 1 means perfect.

- 58 experiments, each with a pass mark written before it ran: 12 passed, 16 partly, 30 failed. Failing is part of the method.

- Chart: a simple ridge regression beat neural, graph, physics and pretrained models. With 2.5 years of gauges, complex models have too little to learn from.

- Table: four of our SRS scientific-quality targets are met in replay. Alerts catch 85% of floods 2.4 days early with 15% false alarms.

- Be upfront about the last row: on flood days the 80% range holds the real flow only 55 to 62% of the time, and the dashboard says so.

- Our new result: kernel ridge improves Chashma by +0.14 to +0.36, confirmed on four years never used to tune it.

**6. Virtual sensors (2 minutes)**

- A virtual sensor estimates a reading where or when no gauge reports, from the gauges around it.

- A neural network rebuilds a dark WAPDA gauge at NSE 0.94, against 0.68 for ridge and 0.50 for GloFAS.

- Filling the gap first keeps Chashma’s forecast working when Tarbela goes dark.

- Satellite water area plus GloFAS works as a flow gauge on wide braided reaches below Jinnah and Chashma.

- Rain: co-located gauges agree at r 0.96, but the best of 20+ models reaches 0.68. The limit is gauge density, not the method.

- Mention V1 honestly: the upper gauges cannot stand in for Guddu and Sukkur. That is why the dashboard hides one gauge at a time.

**7. Progress (1 minute)**

- The orange line is today. Left of it is done and backed by dated commits and the progress log.

- Next: models into tested Darya code in January, full API and replay in February, what-if scenarios in February and March, then logins, evaluation and deployment.

**8. Requirements and testing (1.5 minutes)**

- 91 functional requirements: 17 implemented, 35 in a prototype, 39 planned. Data collection is almost complete; scenarios and administration are the big remaining blocks.

- 45 non-functional requirements: 7 implemented, 15 in a prototype. Most planned ones are performance, reliability and security, which arrive with deployment.

- 20 SRS test cases: 2 passed, 5 met in experiments, 1 partly, 12 waiting for later releases.

- Automated tests run today: 294 backend unit tests and 14 dashboard tests pass. 57 more backend tests need the database.

**9. Live demo (3 to 4 minutes)**

- Replay 2022: move the slider into August, open a site panel (forecast, range, measured skill), watch risk move downstream, switch off a gauge, open an alert and read its reasons.

- If the demo fails, talk over the screenshot.

**10. References**

- Leave it up during questions.

## Key terms, one sentence each

| Term | Say it like this |
|---|---|
| Persistence | The simplest forecast: tomorrow’s flow equals today’s. Every score is measured against it. |
| Skill (pNSE, persistence-NSE) | How much of persistence’s error we remove: 0 = no better than persistence, 1 = perfect, below 0 = worse. |
| NSE (Nash-Sutcliffe efficiency) | The standard hydrology score for how well estimated flows match measured ones: 1 = perfect, above 0.75 is very good, 0 = no better than the average. |
| Lead (day 1, 2, 3) | How many days ahead the forecast is for. |
| Ridge regression | A linear model that adds up recent upstream flows with weights, with a penalty that stops it overfitting a short record. |
| Kernel ridge (RBF) | Ridge with a smooth curve instead of a straight line, so it can bend at flood flows and near a full reservoir. |
| CRPS | An error score for a forecast that comes with a range: it rewards being close and being honestly sure. Lower is better. |
| 80% range | The band we expect the real flow to fall inside on 8 of 10 days. If it falls inside far less often, the band is too narrow. |
| Conformal prediction | A way to build ranges from past errors that guarantees roughly the stated coverage. Adaptive (AgACI) widens the band after misses; Mondrian keeps a separate band for each size of estimate. |
| Leakage | A test accidentally using data that arrived after the forecast time. It makes scores look better than real life. Our 28 leakage tests check for it. |
| As-of | Building inputs only from values that had arrived by the forecast time (08:00 PKT). |
| Pre-registration | Writing the hypothesis and its pass mark down and committing it before running the experiment, so we cannot move the goalposts. |
| Both-years rule | A result counts only if it wins in both test years, with a 95% bootstrap interval above zero. |
| Placebo | Feeding a fake version of a new input (for example weather from another year). If the placebo helps as much, the input itself is not the reason. |
| Fill-first | When a gauge is dark, estimate its missing values from neighbours first, then forecast. |
| Virtual sensor | A model that estimates a reading where or when no gauge reports, from the gauges around it. |
| Kriging | A classic method that estimates rain at a point from nearby gauges, weighting them by how strongly rain is shared at that distance (the correlogram). |
| GloFAS | The global flood model run by Copernicus (ECMWF). It covers every site but is a model, not a measurement. |
| AUC, Brier skill | Scores for a probability forecast: AUC 1 = perfect ranking of rainy and dry days; Brier skill above 0 = better than always guessing the average chance. |

## Every experiment explained

The experiments fall into four families: forecasting at the gauged sites (Rounds 1 to 6), virtual flow sensors, virtual rain gauges, and the lower-Indus test V1. All forecasting runs use one frozen dataset (309,427 rows, fingerprint 4950843294d9), test years 2022 and 2025 (later 2025 and 2026 forward in time), and the both-years rule.

### Round 1: what works at all (E0 to E11, EO-1)

| ID | Question | Result | What to say |
|---|---|---|---|
| E0 | What data really exists, without leakage? | 6 of 21 sites measured, from Jul 2022; only 5 High-flood days in total | This sets the ceiling for everything else. |
| E1 | How good are simple baselines? | Ridge gains about 0.4 skill at Jinnah and Chashma, 0.03 to 0.2 at the dams | The model to beat. LightGBM, trend, climatology and Muskingum routing do not beat it. |
| E2 | Do neural sequence models help? | Pure networks about 0.1; ridge plus a network ties ridge | Too little data for deep models. |
| E3 | Does river topology help (graph networks)? | No; reversed and random graphs do as well | The graph structure is not what the model uses. |
| E4 | Does rain help? | +0.02 to +0.05 at the main stem; only future rain (an upper bound) helps clearly | Flow here is mostly snow, glacier melt and dam release, not today’s rain. |
| E5 | Can it forecast with gauges dark? | Plain model collapses to negative skill; fill-first and node dropout keep 0.3 to 0.4 | Basis for Darya’s fill-first design. |
| E6 | Are the uncertainty ranges honest? | Adaptive conformal (CMAL + AgACI) best: 70 to 74% coverage at Low and above, vs 61 to 64% raw | Best available, still under 80% on flood days. |
| E7 | How much do observations correct a twin? | Gain 0.6 to 0.9 at day 1, fades in 2 to 4 days | Fresh data matters most for the next day. |
| E8 | Does regulation-aware routing win? | No (0.26 to 0.32 vs 0.45); with true releases it matches ridge | The hard part is the dam release, not the river. |
| E9 | Can models forecast beyond the training range? | Trees cannot; peak-weighted loss helps (+0.07 at the main stem) | Matters for floods bigger than 2022. |
| E10 | Do foundation models help? | Zero-shot Chronos about persistence | Pretrained time-series models do not know this river. |
| E11 | How good is GloFAS? | No skill at 1 to 3 days at gauged sites; misses 2022 and 2025 peaks | Why we do not just use GloFAS. |
| EO-1 | Is Sentinel-1 water area useful? | Shows the 2022 and 2025 patterns; peaks are lower bounds | A map layer, not a forecast input. |

### Round 2: how honest are the numbers (N2 to N6, N10)

| ID | Question | Result |
|---|---|---|
| N2 | What if WAPDA publishes a day late? | Main-stem day-1 forecast becomes worse than timely persistence; all 24 delay costs significant |
| N3 | How much does cross-validation flatter real time? | Main-stem ridge at day 2: 0.36 cross-validated, 0.23 forward in time |
| N4 | Can a hurdle model predict dam releases? | Ties ridge; whether a release moves is barely predictable. Safe fallback at Mangla |
| N5 | Do flow-dependent ranges fix flood-day coverage? | No; keep CMAL + AgACI |
| N10 | Is Chronos fairly compared? | On equal inputs it equals an own-lags ridge; its gap came from missing upstream inputs |
| N6 | How good is the whole system, replayed day by day? | About 10% better CRPS than calibrated persistence in 2025 and 2026; fill-first rescues Chashma when Tarbela is dark |

### Rounds 3 to 6: adding information (pre-registered, forward in time, 2025 and 2026)

| ID | Idea | Verdict |
|---|---|---|
| S1 | Snow, temperature and melt features (ERA5) | Fails; the early-melt gain is matched by a placebo, so it is just the season |
| S2 | Archived ECMWF rain forecasts | Fails; the one passing cell also passes with shuffled rain |
| S3 | Ridge pulled toward a GloFAS-learned prior | Fails; the prior comes out as zero |
| S4 | A seasonal-change column from GloFAS | Fails; the gauge-based version helps at day 14, a standard baseline |
| R1 | Weekly refits, recency weighting | Fails; moves scores by -0.03 to +0.04 |
| R2 | Averaging ridge with persistence | Fails, and worse: ridge’s change is real signal |
| R3 | Correcting with the latest error | Fails; errors do not persist enough |
| R4 | Pooling the 7 series | Fails; hurts the headwaters |
| R5 | Kernel ridge and nearest analogues | Fails its bar, but kernel ridge positive at every main-stem cell |
| R5C | Kernel ridge, confirmed on 2022 and 2024 | Passes: Chashma day 1 +0.14 to +0.36, Tarbela outflow days 3 and 7 +0.05 to +0.35, above zero in all four years |
| R6 | Reservoir full-pool switch | Fails; the rule is true but the switch adds inflow-forecast error |
| R7 | HBV snow and glacier model with ensembles | Fails as a forecaster, though it simulates Tarbela inflow well (KGE 0.84, 0.85) |
| R8 | LSTM pretrained on GloFAS, fine-tuned on gauges | Fails; nearly ties ridge in 2026 only |

**The lesson to say out loud:**  with 2.5 years of gauges, adding information (weather, physics, simulations, other series) does not beat a linear model on the last few days of flow. Only a different function of the same inputs does: kernel ridge captures how regulation and flood flows bend the relationship.

### Virtual flow sensors (B1 to B3, X3, V1)

| ID | Question | Result |
|---|---|---|
| B1 | Rebuild a WAPDA site’s inflow while its gauge is dark | MLP NSE 0.94, SVR 0.94, GRU 0.93; ridge 0.68; GloFAS raw 0.50 |
| B2 | A site that never had a gauge | GloFAS best (0.50); learned models do worse |
| B3 | GloFAS flow at a site left out of the network, from neighbours | Random forest NSE 0.98 |
| X3 | Sentinel-1 water area as a flow gauge | Below Jinnah and Chashma, area + GloFAS lifts NSE by +0.18 and +0.24, to 0.64 to 0.74; useless in gorges and dam ponds |
| V1 | Upper gauges standing in for Guddu and Sukkur | Fails its rule; one hidden station with gauges on both sides works (Guddu 0.96), a whole missing stretch does not |

### Virtual rain gauges (Track A, X1 to X9)

Setup: estimate a day’s rain at a PMD station the model never saw, from other stations that day. Train 1981 to 2009, test 2010 to 2015 (includes the 2010 flood). 20+ models compared: nearest gauge, IDW, kriging, splines, ridge, kNN, SVR, forests, LightGBM, MLP, attention models, graph networks, ensembles.

| ID | Question | Result |
|---|---|---|
| Track A | Which model is best? | They nearly tie: MLP r 0.69, LightGBM 0.69, kriging 0.68 |
| X1 | How good could a virtual gauge ever be? | Gauges under 5 km apart agree at r 0.92, so the ceiling is about 0.96; the gap is network density |
| X1b | Does a two-scale correlogram help? | Yes where the network is dense: 0.053 to 0.056 mm better than ordinary kriging, ties the MLP; hurts on a half-density network |
| X8 | Can the network decide when to use it? | Mostly: chosen per month, 0.070 mm better than ordinary kriging; on very sparse networks ordinary kriging is still safest |
| X2 | Where should new gauges go? | Smart rules barely beat random; suggested sites: Waziristan to Zhob, Balochistan, Thar and Cholistan |
| X5 | What did PMD’s 2011 expansion buy? | Error fell 5.49 to 5.24 mm; achieved 34% of an optimal design of the same size |
| X4 | Are PMD readings on the wrong day? | No: 89 of 91 stations line up with neighbours on the same day |
| X6 | Honest ranges for rain? | Mondrian conformal: wet-day coverage 32% to 64%, heavy-rain 20% to 48% |
| X7 | Probability of heavy rain? | 20 mm or more: Brier skill 0.33, AUC 0.95; nearest gauge -0.07 |
| X9 | Can correlations find wrong gauge coordinates? | No; correlations cannot place a gauge better than about 50 km |

## The novelties and how to pitch them

Pitch each novelty in four beats: the claim, the evidence, why it matters, and its honest limit. Lead with the first three; they are the strongest. Say “to our knowledge” rather than “first ever” unless you have checked the literature.

| # | Novelty | Evidence | Why it matters | Honest limit |
|---|---|---|---|---|
| 1 | A leakage-checked, pre-registered benchmark of flow forecasting on the regulated upper Indus, using WAPDA’s own daily data | 58 experiments, about 25 method families, frozen dataset, pass marks committed before each run, placebo controls, both-years rule | Shows which ideas really work in a data-poor, regulated basin, and which only seem to. The protocol transfers to other basins | Only 6 gauged sites and 2.5 years; small effects cannot be seen |
| 2 | Kernel ridge beats the linear model, and we know where and why | R5C: Chashma day 1 +0.14 to +0.36, Tarbela outflow days 3 and 7 +0.05 to +0.35, above zero in four years incl. two never used for tuning | The gain sits on flood flows and near full reservoir pool, exactly where regulation bends the relationship | Unsafe at Mangla; three named cells, not every site |
| 3 | Virtual sensors keep the twin running when gauges go dark | B1: dark gauge rebuilt at NSE 0.94 (ridge 0.68, GloFAS 0.50). E5 and N6: fill-first keeps Chashma’s forecast alive (+0.5, +1.6) | In floods, gauges fail or reports stop. Darya can quantify what a broken gauge costs, an argument for data sharing | A site that never had a gauge still needs GloFAS (0.50); V1 shows a whole missing stretch cannot be rebuilt |
| 4 | An “as-of” twin: every value stores when it arrived, so any past day replays exactly as known then | 28 leakage tests; N2 shows a sheet one day late makes the main-stem forecast worse than an on-time persistence forecast | Turns a dashboard into a fair test bench, and shows agencies that timeliness matters as much as models | WAPDA’s 08:00 release time is an assumption still to verify |
| 5 | A measured information ceiling for rain virtual gauges | X1: co-located gauges agree at r 0.92, ceiling about 0.96; best of 20+ models 0.68 | Explains why 20+ models tie: the limit is gauge density, not the algorithm. Points investment at gauges, not models | PMD data only to 2015; coordinates approximate |
| 6 | A two-scale correlogram that brings classic kriging level with neural models, with a rule for when to use it | X1b, X8: 0.05 to 0.07 mm better than ordinary kriging, ties the MLP, no training, 1 second per fold | Explainable, cheap, and safe by default | Gain is small; on very sparse networks ordinary kriging is still safest |
| 7 | Calibrated heavy-rain probabilities and honest ranges at ungauged points | X7: AUC 0.95, Brier skill 0.33 at 20 mm. X6: wet-day coverage 32% to 64% with Mondrian conformal | Gives a usable “chance of heavy rain here” where there is no gauge | Heavy-rain coverage (48%) still below 80% |
| 8 | Satellite water area as a flow gauge, and which reaches it works on | X3: +0.18 and +0.24 NSE over GloFAS below Jinnah and Chashma | A cheap gauge on wide braided reaches | Useless in gorges and dam ponds; only 2 such gauged reaches |

**Your one-line pitch:**  “On a river with 2.5 years of public gauge data, we showed honestly which forecasting ideas work, found one new model that does, and built virtual sensors that keep the forecast running when gauges fail.”

**Why the negative results are a contribution, not a weakness:**  most papers only report what worked, so others waste time repeating failures. A pre-registered map of 25 failures, each with its reason (too little data, the season, the dam operator), is useful to anyone forecasting a data-poor river.

## Questions they are likely to ask, with answers

Keep answers to three sentences: the answer, the evidence, the limit. If you don’t know, say what you would check and how.

### The problem and the data

**Why not just use GloFAS? It already forecasts every river.**  We tested it (E11): at our gauged sites GloFAS has no skill 1 to 3 days ahead and missed the 2022 and 2025 peaks. Against 199 measured FFC peaks it is far too low on the Chenab, Kabul and Jhelum and too high downstream. It is a useful input for ungauged sites, which is how we use it.

**Only 6 measured sites since 2022. Isn’t that too little to say anything?**  Yes for small effects, which is why we only accept results that win in both test years with an interval above zero. The data shortage is itself a finding: it explains why complex models fail. FFC daily flows (19 sites, 2014 to 2023) are now loaded to widen the record.

**Is the WAPDA data official? Can you publish with it?** 
WAPDA shared its daily operations sheets with us; we keep the original files unedited and record the source of every value. Say what your agreement with WAPDA allows, and that the paper reports results, not the raw data.

**Which institutes did you work with?** 
We visited NDMA, where Dr. Junaid Aziz Khan, Deputy Manager of the Technical Wing, agreed to be our industrial supervisor on behalf of NDMA. WAPDA and PMD provided data: WAPDA’s daily dam and barrage operations, and PMD’s daily rainfall at 120 stations.

**How do you handle bad values?** 
We flag them, never silently fix them; the models skip flagged values. FFC peaks with a scrambled PDF layer were copied by hand and checked against WAPDA (within a few percent) and FFC daily flows (median ratio 0.99).

### The method

**Why should we trust your scores?** 
Three guards: every value stores when it arrived, so no test sees the future (28 leakage tests); the pass mark is written down before each run; and a result must win in both test years. We also report forward-in-time scores, which are lower (0.23 vs 0.36), instead of only the flattering ones.

**What is persistence and why compare to it?** 
It is the forecast “tomorrow equals today”. River flow changes slowly, so it is surprisingly hard to beat; a model only earns its place if it beats it.

**Why did deep learning and graph networks lose?** 
They need many years of data; we have 2.5 years at 6 sites. A graph network did no better with a reversed or random graph (E3), so it was not using the river structure. A pretrained model (Chronos) equals a simple ridge on the same inputs (N10).

**What is a placebo here?** 
We replace a new input with a fake version, such as weather from another year. If the fake helps as much, the real input is not the reason. Snow features (S1) and rain forecasts (S2) failed this way.

**Isn’t 30 failures out of 58 a bad result?** 
It is what honest testing looks like: each failure has a reason, and together they show where the limit is (data, not models). Reporting them saves others from repeating them, and it is part of the contribution.

**Why kernel ridge, and why does it work?** 
It is ridge with a smooth curve instead of a straight line. Its gain sits on flood flows at Chashma (65 to 80% of it above 300,000 cusecs) and near full pool at Tarbela, where dam rules bend the relationship. It was confirmed on 2022 and 2024, years never used to choose it.

**How did you choose the 80% ranges?** 
Adaptive conformal prediction (AgACI) on top of the model’s own spread. It gives 74 to 79% overall, but only 55 to 62% on flood days, and the dashboard shows that to users.

### The results

**Your skill is 0.14 to 0.22. Isn’t that low?** 
It is the median over 19 sites, many of them below dams where operators decide the flow. At the main stem the gain is 0.2 to 0.4. Skill against persistence is a strict score: 0.2 means removing a fifth of persistence’s error.

**How were the alert numbers measured?** 
By replaying 66 past flood events with only data available at the time: 85% were alerted, on average 2.4 days early, with 15% false alarms, against 32% for a simple on/off rule. The SRS target is 80% caught with at most 20% false alarms.

**Why can’t you predict dam releases?** 
Operators decide them, and the data shows almost no pattern (N4). At Mangla in 2025 releases were flat, so we assume the last release continues there. With true releases, our routing matches ridge (E8), so the river part is solved; the decision is not.

**What is a virtual sensor and how is it different from interpolation?**  It estimates a reading where or when no gauge reports. For flow, a learned model uses the other gauges’ recent history (NSE 0.94), far better than averaging (ridge 0.68). For rain, we compared 20+ methods including kriging and measured the ceiling.

**What does V1 tell you?** 
Four upper gauges cannot stand in for Guddu and Sukkur in a flood like 2022, probably because water joined below Chashma. One hidden station with gauges on both sides can be rebuilt (Guddu 0.96). That is why the dashboard hides one gauge at a time.

### The system

**What makes this a digital twin and not just a dashboard?** 
It keeps a versioned state of the river network, updated from real data, can answer what was known at any past time, forecasts the network forward, and will run what-if scenarios on a copy.

**Why PostgreSQL with PostGIS?** 
One database for observations, river shapes and results; PostGIS answers map questions such as which stretches a satellite image covers (ADR-026).

**Why a daily batch, not real time?** 
Our sources update once a day at most, so batch is simpler, cheaper and runs on one small server without a GPU.

**How does it scale to more sites?** 
Adding a site is a data change and a migration; adding a source is one collector, one table, one migration and one decision record (NFR-MNT-02).

**Is it secure?** 
Keys are kept out of git, all SQL goes through the ORM, and logins, roles, HTTPS and upload checks are planned with deployment (NFR-SEC-01 to 08).

### Requirements, testing and plan

**How do you know what is done?** 
Every requirement in the SRS has a status: 17 of 91 functional requirements implemented, 35 in a prototype. Every done cell on the progress chart is backed by dated commits and the progress log.

**What testing have you done?** 
294 backend unit tests and 14 dashboard tests pass today; 57 integration tests need the database. Of the 20 SRS test cases, 2 passed, 5 are met in experiment code and will be repeated as system tests, 1 is partly checked.

**What is left, and will you finish?** 
Models into tested code (January), full API and replay (February), what-if scenarios (February to March), then logins, evaluation and deployment by June. Data collection, the database and the dashboard are already built.

**What would you do with more time or data?** 
Get measured flows for the other 15 sites from FFC and FFD, verify when WAPDA publishes each day, and calibrate scenario routing on FFC barrage records.

**Will you publish?** 
Yes, aiming at multidisciplinary hydrology venues: the pre-registered benchmark with the kernel ridge result, and the virtual-sensor work.
