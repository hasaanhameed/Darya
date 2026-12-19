# Novel methods: what limits a virtual sensor, and where to add real ones

Exploratory experiments, December 2026, branch `feat/novel-methods-experiments` (from `feat/virtual-sensor-experiments`).
Nothing here is wired into the backend, and nothing is an official flood warning.

Rounds 1 to 6 on the `experiments` branch already tried almost every forecasting idea at the 6 gauged WAPDA nodes:
snow, IFS rain forecasts, a GloFAS prior, HBV and LSTM transfer. Only kernel ridge held up. So this round looks
elsewhere: **the limits of the rain virtual gauges, the design of the gauge network, satellite flow gauges and
honest uncertainty.**

## Results in one table

| ID | Question | Answer |
|---|---|---|
| X1 | How good can a rain virtual gauge ever be? | Gauges < 5 km apart agree at r = 0.92, so the daily ceiling is r ≈ 0.96. The best model gets 0.68. The gap comes from network density, not the model: that is why 20+ models tie. Heavy rain (top 1% monsoon days) is shared by only 30% of gauge pairs 5–10 km apart. |
| X1b | Does a better correlogram help? | **Yes, where the network is dense enough.** Kriging with a two-scale (convective + synoptic) correlogram beats ordinary kriging by 0.053–0.056 mm RMSE (95% CIs exclude 0) in the `main` and `allyears` settings, and ties the best learned model (MLP) on the whole leaderboard, with better KGE and heavy-rain CSI. Small gain with whole regions held out (`block`, −0.026). **It hurts on a half-density network** (`thin50`, +0.066): with only 35 gauge pairs under 50 km the short scale cannot be fitted, so fall back to a single exponential there. No training, 1 s per fold. |
| X2 | Where should new gauges go, and do smart rules beat random? | **Only slightly.** Adding held-out gauges to the network by rule (5 fold rotations, scored on other held-out gauges, 2010–2015): per gauge, every rule is within noise of random (8 gauges added: A-optimal 0.060 mm RMSE gain, random 0.057). Declustered (per area), the model-based rules edge ahead (12 gauges: A-optimal 0.109, random 0.086; 8 gauges: farthest 0.073, random 0.054), but the rotation ranges overlap. Suggested sites: the Waziristan–Kurram–Zhob belt, Balochistan and the Thar/Cholistan deserts. The 9 Lahore gauges add almost nothing to interpolation; Dalbandin, Panjgur and Zhob are the hardest to lose. |
| X3 | Can Sentinel-1 water area act as a flow gauge? | **On wide braided reaches, as a partner to GloFAS.** Below the Jinnah and Chashma barrages, area tracks measured flow as well as GloFAS does (Spearman 0.77–0.83; area alone ties GloFAS). Area + GloFAS lifts leave-one-year-out NSE by +0.18 (95% CI 0.02–0.33) and +0.24 (0.12–0.39), to 0.64–0.74. **In narrow channels, gorges and dam ponds, area is useless** (it hurts at 4 of 5 such reaches). A shared uncalibrated curve does not transfer to an ungauged reach. |
| X4 | Are PMD readings booked against the wrong day? | **No.** 89 of 91 stations line up best with their neighbours on the same day, and no station-year shift is significant. |
| X5 | What did PMD's ~50 new gauges (2011+) buy? | Virtual-gauge RMSE at the 63 old stations fell from 5.49 to 5.24 mm (gain 0.25, CI 0.15–0.33), most of it where the nearest neighbour moved > 10 km closer. By the model's kriging variance, the expansion achieved 34% of an optimal design of the same size (12 optimal sites would match it). X2 shows this optimality is not visible at existing gauge sites. |
| X6 | Can the virtual gauge give honest ranges? | A single calibrated range looks right on average (81% inside an 80% range) but covers only 32% of wet readings and 20% of heavy ones. **Mondrian conformal** (a separate range per size of the estimate) keeps the average at 82% and raises wet-day coverage to 64% and heavy-rain coverage to 48%. Same-day calibration from the visible gauges helps too. |

## Round 2: going deeper (X7–X9)

| ID | Question | Answer |
|---|---|---|
| X7 | Can a virtual gauge give the **probability** of heavy rain, and does indicator kriging (its own, shorter correlogram) beat "amount, then a threshold"? | **Probabilities work; indicator kriging adds nothing.** A logistic calibration of the nested-kriging amount and its error scale gives Brier skill 0.33 at ≥ 20 mm (AUC 0.95) and 0.23 at ≥ 50 mm, and is reliable across bins. The nearest gauge alone has *negative* skill (−0.07 at 20 mm). Plain indicator kriging is slightly worse than the calibrated amount; adding it to the calibration helps by < 0.1% of the Brier score (significant, but negligible). The fitted indicator correlogram has a nugget of about 0.6 in the monsoon: most of the "did it pass 20 mm" signal is not shared at today's gauge spacing, which agrees with X1. One flaw to fix before use: in the monsoon the calibration under-forecasts (mean 0.036 vs 0.041 observed), so it should be fitted per season. |
| X8 | Can the network itself decide when the two-scale correlogram is safe (to fix X1b's `thin50` loss)? | **Mostly.** Each fold and month picks single or nested by leave-one-out RMSE at visible gauges. It beats ordinary kriging on `main` (−0.070 mm, CI −0.103 to −0.039), `allyears` (−0.059), `block` (−0.024) and `thin75` (−0.040), and beats always-nested on `main` (−0.017) and `thin50` (−0.057). But on sparse networks it still loses a little to ordinary kriging (`thin50` +0.009, `thin25` +0.037, both significant). It chooses nested in 51 of 60 fold-months on `allyears` but only 17 of 60 on `thin25`. Use `kriging_auto` as the default; on very sparse networks, plain ordinary kriging is still safest. |
| X9 | Can a gauge's rain correlations with its neighbours tell us if its listed coordinates are wrong? | **No; a clear null.** The search could not find its way back from a 40 km shift (23% recovered, median error 52 km after search), and the best-fit point for correctly listed gauges sits a median 51 km away. Daily rain correlations do not pin a gauge down better than about 50 km, so the 6 "flagged" gauges (Dalbandin, Zhob, Jacobabad, Muzaffarabad, Okara, Pattan) should not be trusted. Two of them sit at the edge of the search grid. Limiting the search to nearer gauges (150 or 250 km) did not help. |

**Is anything in Round 2 more novel than Round 1?** Not in a way that changes the picture. X7 gives the first calibrated
heavy-rain probabilities for Darya's virtual gauges, a useful product. But the "novel" part (indicator kriging) lost
to the plain route. X8 turns X1b into a safe default but does not raise the ceiling. X9 is a null. The main
Round 1 conclusion stands: skill is limited by how dense the gauge network is, not by the method.

## What is new here
- **An information ceiling for rain virtual gauges**, measured from co-located gauge pairs, and the finding that
  the existing correlogram treats a third of the daily signal as noise.
- **A two-scale correlogram** that brings classic kriging level with the best neural model.
- **Network design tested against real held-out gauges**, and a natural experiment on the real 2011–2015 expansion.
- **A satellite rating curve** per reach, and which reach types it works on.
- **Same-day and Mondrian conformal ranges** for virtual rain gauges, with coverage checked on wet and heavy days.

## Files
| File | Job |
|---|---|
| `x1_rain_ceiling.py` | Gauge-pair correlation and tail dependence against distance; skill against accumulation window |
| `x1b_nested_kriging.py` | Ordinary kriging with a two-scale correlogram (`kriging_nested`) |
| `compare_rain.py` | Paired comparison of two saved rain models with a day-block bootstrap |
| `x2_network_design.py` | Placement rules (random, farthest, max variance, A-optimal) on held-out gauges; suggested sites; gauge value |
| `x3_satellite_rating_curve.py` | Sentinel-1 water area against measured WAPDA outflow, gauged and ungauged rating curves |
| `x4_day_offset_qc.py` | Day-offset audit of PMD records against leave-self-out neighbour estimates |
| `x5_network_expansion.py` | Natural experiment on the 2011–2015 network expansion |
| `x6_same_day_conformal.py` | Interval methods for virtual rain gauges, coverage on unseen gauges |
| `x7_heavy_rain_probability.py` | Heavy-rain probabilities: indicator kriging vs calibrated amount; Brier, AUC, reliability |
| `x8_adaptive_correlogram.py` | Per-month choice of single or nested correlogram by leave-one-out RMSE (`kriging_auto`) |
| `x9_coordinate_audit.py` | Locates each gauge from its rain correlations; split-half and recovery checks |
| `make_figures.py` | Figures in `results/figures/` |

## Running
From this folder, with the backend venv: run the scripts in the order above, then `python make_figures.py`.
They read the caches of `../virtual_sensors/` (`C:/Darya/data/derived/virtual_sensors/`). Predictions and
per-scene tables are derived data and go to `C:/Darya/data/derived/`, never into git.

## Limits
- Rain: PMD 1981–2015 only, station coordinates approximate (±0.05°), one fold seed (42). Test years 2010–2015.
- X2/X5 placement is judged by the kriging variance of one correlogram model. Held-out gauges sit where PMD
  already has gauges, so the empirical test cannot reward coverage of empty areas.
- X3: about 100 full-coverage scenes per reach, 2022–2026, 7 gauged reaches; only 2 are wide braided reaches.
- X6: heavy-rain coverage (48%) is still well below nominal.
