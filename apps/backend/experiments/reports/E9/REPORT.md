# E9: Extreme-aware training and extrapolation test

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked whether the models can forecast flows beyond what they were trained on, and whether training changes help. 2022 and 2025 exceed much of the training record, but with only 5 High-category days in the whole record, "beyond the training range" has to be tested mostly by stress tests and by the upper part of the flow range.

- **All models under-forecast the high flows, and ridge does it least badly among the plain models.** On days at or above FFC Medium, ridge forecasts 84–88% of the observed volume at Jinnah and Chashma at lead 2; LightGBM 83–86%. On days at or above Low it is 90–95% at the main stem and 78–91% at Warsak.
- **A peak-weighted loss helps the tail without hurting the rest.** Weighting large flows more (weight 1 up to 5 by flow rank) raises main-stem persistence-NSE at lead 2 from 0.45 / 0.44 to 0.52 / 0.47 (2022 / 2025). On days at or above FFC Medium at Chashma it lifts the persistence-NSE from 0.14 to 0.24 (2022) and from 0.28 to 0.46 (2025). At the headwaters it gains a few hundredths.
- **Synthetic larger floods help the tail at the main stem but hurt the headwaters.** Copying monsoon rows with every flow multiplied by 1.5, 2 or 3 and refitting (ridge) gives Medium-or-above scores at Chashma of 0.32 (2022) and 0.45 (2025), and raises the volume ratio to 0.86–0.99. Together with the peak weighting, it reaches 0.37 and **0.71** at Chashma Medium+. But at the headwaters (dams), where flows are release decisions and not a proportional pass-through, it lowers lead-2 scores (to −0.05 to 0.05) because the scaled copies teach a relation that does not exist there. So the augmentation fits **pass-through reaches only**.
- **Trees put a ceiling on extrapolation.** In the stress test (Tarbela, Warsak and Ghazi Barotha flows multiplied by 1.2 to 3), the LightGBM forecast at Jinnah barely moves (+3% at scale 3, even −2% in 2025). Ridge responds more (+22% in 2022, +18% in 2025) but far less than proportionally, because its forecast is anchored on Jinnah's own last flow. The E8 routing network responds almost proportionally (153k to 373k cfs in 2022); that is plausible physics but untested against real extremes. Scale 3 is 3 times the Tarbela training maximum, a larger flood than has ever been measured, so treat it as a model-behaviour test only.
- **Leave-one-flood-out is not possible.** Only 2022 has High-category days (3 at Warsak and 2 at Chashma). The five-fold rotation of E1 is the only rotation available; the tail tables cover all five held-out years.

How sure: with 5 High days and 2 test seasons these are direction-of-effect results. Main-stem tail improvements appear in both 2022 and 2025 for the peak-weighted loss. No bootstrap intervals were computed for the tail subsets (too few days, 5 to 60 per series), so none of the tail gains meets the plan's both-years interval rule.

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config, code | `experiments/configs/E9.toml`; `app/forecast/extrapolation.py`; `scripts/run_experiment_e9.py` |
| Models | ridge; ridge with peak weights; ridge on real plus scaled copies; both; LightGBM; LightGBM with scaled copies. Same inputs and selection rules as E1 (settings chosen on supplementary years only) |
| Scaled copies | monsoon (Jun–Oct) training rows with all flows multiplied by 1.5, 2 and 3 (the plan's "route scaled events through the E8 router" is replaced by this, because the router was not accurate enough to trust) |
| Folds | all five held-out years; primary 2022, 2025 |
| Compute | 524 s on a laptop CPU |
| Command | `python -m scripts.run_experiment_e9` |

## 3. Figures
![Stress test](stress_test_upstream_scale.png)

## 4. Tables
`scores_by_series.csv`, `upper_tail_scores.csv` (days at or above FFC Low and Medium), `upper_tail_pnse_lead2.csv`, `upper_tail_bias_ratio_lead2.csv`, `stress_test_upstream_scale.csv` (also lists the scaled Tarbela peak as a multiple of the training maximum).

Persistence-NSE at lead 2, days at or above FFC Medium (Chashma):

| Model | 2022 | 2025 |
|---|---|---|
| ridge | 0.14 | 0.28 |
| ridge, peak-weighted | 0.24 | 0.46 |
| ridge, scaled copies | 0.32 | 0.45 |
| ridge, peak-weighted and scaled | 0.37 | 0.71 |
| LightGBM | −0.04 | 0.08 |
| LightGBM, scaled copies | −0.48 | 0.43 |

Main stem, median persistence-NSE at lead 2, monsoon (2022 / 2025): ridge 0.45 / 0.44; peak-weighted 0.52 / 0.47; scaled 0.48 / 0.36; both 0.42 / 0.44; LightGBM 0.31 / 0.33; LightGBM scaled 0.21 / 0.32.

Mean Jinnah forecast relative to scale 1 (stress test, 2022):

| Model | ×1.5 | ×2 | ×3 |
|---|---|---|---|
| LightGBM | 1.02 | 1.03 | 1.03 |
| ridge | 1.07 | 1.13 | 1.22 |
| ridge, scaled copies | 1.10 | 1.17 | 1.29 |
| LightGBM, scaled copies | 1.04 | 1.08 | 1.14 |

## 5. What this means for the next steps
- **Adopt the peak-weighted ridge as the main candidate baseline** for the main stem, because it helps both years and costs nothing.
- **Use scaled-event augmentation only where reaches are pass-through** (Jinnah, Chashma), not at the dams. Real extremes at the eastern rivers cannot be tested until their gauges exist.
- **Do not use tree models for extrapolation;** they cannot predict above the flows they have seen.
- **Data problem:** there is not a single High-category day in 2025 at the six measured nodes, and 2025 was the record flood on the eastern rivers; the extrapolation question can be answered properly only with gauges there.
