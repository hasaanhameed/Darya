# Experiment results, E0 to E11, EO-1 and Rounds 2 to 6

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*
Written 2026-12-06. Data: `observations_4950843294d9.csv` (WAPDA, GloFAS, IMERG Late, Sentinel-1). Every experiment has its own `REPORT.md` in its folder; `LEADERBOARD.md` ranks all models.

## The short version
1. **Only 6 of 21 nodes have measured flow, and only from Jul 2022.** Four monsoons, five High-category days in total, none in 2025 (E0). Almost every conclusion below is limited by this.
2. **A linear model on the upstream flows is the model to beat.** On the main stem (Jinnah, Chashma) ridge gains about 0.4 persistence-NSE over "yesterday's flow" at leads 1–3, in both 2022 and 2025. At the dams the gain is 0.03–0.2 (E1).
3. **Nothing more complicated beat it.** Pure neural networks (E2, ~0.1), graph models (E3, no better than reversed or random graphs), physics-structured routing (E8, 0.26–0.32), LightGBM (E1), Chronos foundation model (E10), GloFAS (E11), rainfall (E4) and satellite inputs (E4, EO-1) all ended at or below ridge. A neural correction on top of ridge ties it (E2, E3).
4. **What does help:** a peak-weighted loss (+0.07 at the main stem in 2022, better on high flows, E9); estimating a dark gauge from the others instead of using the average (E5: plain ridge collapses to negative skill, both remedies keep most of it); adaptive conformal intervals (E6: 80% intervals cover 70–74% of days at Low and above, against 61–64% raw and 54–64% with frozen calibration).
5. **The hard part is the dam release,** not the river routing. Given the true releases, the routing network matches or beats ridge (E8); the release decision itself is not predictable from the data (Mangla 2025 releases were flat; persistence is nearly perfect there and every model that moves loses).

## Results by experiment
| ID | Question | Answer | Report |
|---|---|---|---|
| E0 | What data exists, without leakage? | 6 nodes measured from Jul 2022; data frozen with availability times | `E0/` |
| E1 | How good are simple baselines? | Ridge gains ~0.4 on the main stem; LightGBM, trend, climatology, Muskingum do not beat it | `E1/` |
| E2 | Do neural sequence models add anything? | Pure networks 0.1 at the main stem; ridge + network ties ridge | `E2/` |
| E3 | Does river topology help? | No; reversed and random graphs do as well | `E3/` |
| E4 | Where does rain help? | A little at the main stem (+0.02 to +0.05); only future rain (upper bound) helps clearly | `E4/` |
| E5 | Can it forecast with gauges dark? | Plain model collapses; fill-first and node dropout keep 0.3–0.4 with one lost | `E5/` |
| E6 | Are the uncertainty ranges honest? | CMAL + AgACI is best but under-covers on high flows; frozen calibration fails in 2022; High+ not testable | `E6/` |
| E7 | How much do observations correct a twin? | Gain 0.6–0.9 at lead 1, fades in 2–4 days, faster downstream; still worse than ridge | `E7/` |
| E8 | Does the regulation-aware routing model win? | No (0.26–0.32 vs 0.45), but with true releases it matches ridge | `E8/` |
| E9 | Can models forecast beyond the training range? | Trees cannot; peak weighting helps; scaled events help pass-through reaches only | `E9/` |
| E10 | Do foundation models help? | Zero-shot Chronos ≈ persistence; ridge learning curve rises from k=1 to k=3 years | `E10/` |
| E11 | How does GloFAS compare? | No skill at 1–3 days at gauged nodes; misses 2022 and 2025 peaks | `E11/` |
| EO-1 | Sentinel-1 water-extent product | Shows the 2022 and 2025 patterns; peaks are lower bounds; not a forecast input | `EO1/` |

## Round 2 (N2 to N6, N10)
Same frozen dataset, folds and both-years rule. Reports in `N2/` to `N6/`.
| ID | Question | Answer |
|---|---|---|
| N2 | What if the WAPDA sheet is published late? | A sheet one day late makes the main-stem lead-1 forecast worse than timely persistence; all 24 main-stem delay costs are significant in both years. The ridge still beats equally stale persistence. |
| N3 | How much does cross-validation flatter real-time skill? | Main-stem ridge at lead 2: 0.36 cross-validated, 0.23 forward in time. |
| N4 | Can a hurdle model predict dam releases? | It ties ridge; whether a release moves is barely predictable. The hard hurdle is a safe fallback at Mangla. |
| N5 | Do flow-dependent intervals fix under-coverage at high flows? | No. The multiplier is about 1; keep CMAL + AgACI. |
| N10 | Is Chronos fair-compared to an own-lags ridge? | On equal information they are indistinguishable. The E10 gap came from the upstream inputs. |
| N6 | How good is the whole system, replayed in real time on 2025 and 2026? | About 10% better CRPS and category probabilities than a calibrated persistence forecast, clearly so in both years. 80% intervals cover only 55 to 62% on flood-level days. Peak weighting is not a clear forward gain over plain ridge (Mangla worse than persistence in 2025). Fill-first rescues Chashma when Tarbela is dark (gain +0.5 and +1.6 pNSE over plain). |

## What this cannot tell us
- Nothing at High category (5 days) and nothing on the eastern rivers of 2025 (no gauges).
- Folds train on years after the test year, so scores are an optimistic upper bound (ADR-033).
- Two test seasons of about 90 days: only large effects are visible. Several comparisons are "no clear difference".
- The WAPDA release time (08:00 PKT the next day) and the 72-hour Sentinel-1 delay are assumptions to verify.

## Not run, and why
Tier (ii) archived rain forecasts (no archive), IMERG Early and PMD gauges (not ingested), pretraining on Caravan or LamaH (no Indus stations, and too slow to download; Round 6 tried transfer from GloFAS instead), the recursive-versus-direct forecast ablation (E2), a neural open loop (E7), hand-labelled flood tiles, HAND and the Copernicus GFM comparison (EO-1; inputs do not exist).

## Biggest next steps
1. Get measured flows for the other 15 nodes (FFC barrage reports, and the 2015+ gauge data request). Everything above is limited by this.
2. Verify when WAPDA sheets are published each day.
3. Build the first end-to-end dashboard slice: ridge (peak-weighted only for the main stem and boundary inflows), fill-first for missing gauges, AgACI intervals (N6). Show interval coverage on flood-level days honestly: it is below nominal.

## Rounds 3 to 5 (snow, rain forecasts, GloFAS prior, seasonal column): nothing cleared its bar
Plans: `docs/PLAN_ROUND3.md`, `docs/PLAN_ROUND4.md`, `docs/PLAN_ROUND5.md`. Each result counts only if it beats a pre-registered bar forward in time in both 2025 and 2026.

| ID | Idea | Cells passing | Verdict |
|---|---|---|---|
| S1 | ERA5 temperature, snow depth, snowfall and degree-day melt features (16 points) | 0 of 6 | Fails. Tarbela and Chashma get clearly worse. The early-melt gain at Jinnah is matched by a placebo (weather from another year), so it is the seasonal cycle. |
| S2 | Archived ECMWF rain forecast (perfect-prognosis training) | 1 of 6 (not forecast-specific) | Fails. The one passing cell also passes with shuffled and climatological rain. Small real gain at Chashma lead 1 (+0.04, not a headline cell). |
| S3 | Ridge pulled toward a prior learned on GloFAS 2015 to 2021 | 0 of 6 | Fails. GloFAS dynamics from 2015 to 2020 predict GloFAS 2021 worse than a constant, so the prior is zero. |
| S4 | One seasonal-change column learned from GloFAS 2015 to 2021 | 0 of 6 | Fails. The GloFAS curve does nothing. The gauge-based version helps Jinnah lead 14 (+0.43 / +0.31), a standard seasonal baseline, not novel. |

Lesson: the short gauge record (from July 2022) is the bottleneck. More columns hurt; the only repeatable signal is the seasonal cycle at 14 days.

## Round 6 (R1 to R8): every remaining family; one confirmed positive result
Plan: `docs/PLAN_ROUND6.md` (with amendments 1 and 2, each written before its run). Grids and bars as in Rounds 3 to 5: forward in time, both 2025 and 2026.

| ID | Family | Cells passing | Verdict |
|---|---|---|---|
| R1 | Online learning (weekly refits, recency weighting) | 0 of 12 | Fails. Weekly refits move scores by -0.03 to +0.04; down-weighting old years hurts. |
| R2 | Forecast combination (ridge averaged with persistence) | 0 of 12 | Fails, and worse: the ridge's change is signal, not noise. |
| R3 | Error correction (newest known error) | 0 of 12 | Fails. Errors are not persistent enough beyond what the lags already carry. |
| R4 | Pooling across the 7 series (scale-free inputs) | 1 of 12 | Fails. The one cell passes for the unpooled control too. Pooling hurts the headwaters. |
| R5 | Kernel ridge (RBF) and nearest analogues | 1 of 12 | Fails its bar, but kernel ridge is positive at every main-stem cell. |
| **R5C** | **Kernel ridge confirmed on 2022 and 2024 (named cells, amendment 1)** | **3 of 6** | **Confirmed.** Chashma lead 1 and Tarbela outflow leads 3 and 7 improve with intervals above 0 in all four years (2022, 2024, 2025, 2026): +0.14 to +0.36, +0.05 to +0.15, +0.13 to +0.35. The gain sits on flood flows at Chashma (65 to 80% of it above 300,000 cfs) and near full pool at Tarbela. Unsafe at Mangla. |
| R6 | Reservoir physics: full-pool switch to the inflow forecast | 0 of 8 | Fails. The rule holds in the data (outflow = inflow near full pool) but the hard switch adds the inflow forecast's error. |
| R7 | HBV-type snow and glacier model with ensemble streamflow prediction | 0 of 9 | Fails. Simulates Tarbela inflow well on unseen years (KGE 0.84, 0.85) but does not forecast changes; as a ridge column it hurts as much as its placebo. |
| R8 | Transfer learning: LSTM pretrained on GloFAS, fine-tuned on gauges | 0 of 9 | Fails. Zero-shot is badly negative; fine-tuning nearly ties the ridge in 2026 only. Cross-basin transfer (GRDC-Caravan) not run: no Indus stations and about 5 KB/s download. |

Lesson: with 2.5 years of gauges, adding information (weather, physics, simulations, other series) does not beat a linear model on the last few days of flows. Only a **different function of the same inputs** does: a smooth nonlinear kernel model captures regulation and flood-flow behaviour where the linear model cannot, and that gain is repeatable across four years.
