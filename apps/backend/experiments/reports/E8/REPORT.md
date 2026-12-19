# E8: Regulation-aware routing network (flagship)

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked whether a model built like the river (dams with an operator policy, routing kernels with an explicit water loss, rain-driven lateral inflow, and a small neural residual) forecasts better than the E1 ridge. **On the data we have, it does not beat ridge overall, but it shows where the remaining error comes from.**

- **Overall, the routing network is behind ridge.** Median persistence-NSE at lead 2 on the main stem is 0.26 (2022) and 0.32 (2025), against ridge's 0.45 and 0.44. At Jinnah alone it is level with ridge (0.42 and 0.38 against 0.44 and 0.33). At Chashma it is clearly worse (0.09 and 0.26 against 0.45 and 0.54). Against ridge, 12 of the 14 series-year comparisons at lead 2 have a bootstrap interval below zero and only 2 above.
- **The operator is the weak link, not the routing.** Give the same network the *true* releases of the dams at test time (ablation iv, an oracle, not a real forecast) and the main stem rises to 0.39 / 0.53 (2022, leads 2 and 3) and 0.44 / 0.49 (2025), at or above ridge (0.45 / 0.40 and 0.44 / 0.40). So once the dam releases are known, the physical routing works as well as ridge. The release decision is what cannot be predicted from the data.
- **A learned release policy does not beat the simplest rule.** Fixing the dam to "pass the inflow through" is very bad at the headwaters (−1.76 at lead 1 in 2022). Fixing it to "hold the last release" is as good as the learned gate (headwater lead 2: 0.06 and 0.03 against 0.03 and 0.03). So the data supports "mostly hold", not a learned operator. Mangla outflow in 2025, where the release is flat, is the failure of the learned gate: −13.5 against ridge's −2.3 and persistence's 0.
- **The pieces that help:** the neural residual (without it the main stem drops from 0.26/0.32 to 0.11/0.27 at lead 2), and the error-correction term (without it Jinnah and Chashma in 2022 fall to −0.66). **The rain-driven lateral inflow does not help** (0.25 / 0.31 with it, 0.26 / 0.32 without), so it is off in the headline model. The bare physics alone is poor at lead 1 (−2.72 in 2022).
- **Physical behaviour is plausible, which ridge cannot promise.** Multiplying the Tarbela and Warsak flows by 0.5 to 3 moves the mean Jinnah forecast almost linearly (153k to 373k cfs in 2022), and Chashma follows with a smaller response (206k to 274k). Learned retention is 57–66% of upstream flow per edge. The learned lag kernels are nearly flat, so lag timing is **not identified** by this short record. This is extrapolation outside the training range and is labelled as such.
- **Volume and peaks:** the monsoon volume error at lead 2 is +7.4% (2022) and −2.2% (2025) at Jinnah, −8.5% and +0.3% at Chashma. Peak size error at Jinnah is +0.9% and −8.3%, at Chashma −16.5% and +0.3%; timing is off by one day throughout. Guddu, Sukkur and Kotri are not measured, so the plan's cumulative Tarbela to Kotri closure cannot be computed.

How sure: two seasons, deterministic training (no seeds: the model starts from fixed values), about 90 days each. The oracle result is a diagnostic, not a forecast skill. The interpretation "operator error dominates" is supported by one comparison (iv against learned) and should be read as a strong hint, not proof.

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config, code | `experiments/configs/E8.toml`; `app/forecast/routing_model.py`; `scripts/run_experiment_e8.py` |
| Model | three dam nodes (Tarbela, Mangla, Warsak): boundary inflow forecast, then release = g × inflow + (1 − g) × last release with a learned gate g; routing edges Tarbela and Warsak to Jinnah, Jinnah to Chashma: a kernel over 4 days times a retained fraction (a sigmoid, so water is never created); optional rain-driven lateral inflow; error correction from the last unexplained difference; neural residual (zero at the start). About 300 parameters |
| Training | Adam, 400 steps, lr 0.03, weight decay 1e-3, loss on the log of the flow; one fit per held-out year (30-day purge) |
| Development | gate penalty and the decision to leave the lateral inflow off were chosen on the supplementary years (2023, 2024, 2026) only: three short grids |
| Compute | about 6 minutes on a laptop CPU |
| Command | `python -m scripts.run_experiment_e8` |

Not implemented from the plan: the Muskingum–Cunge celerity form (a free kernel is used instead), the storage mass balance from reservoir level (level only feeds the gate), and the Kabul, Sindh drain and Indian-reach lateral nodes (their gauges are unmeasured). The what-if test changes upstream flows, not a barrage withdrawal, because no barrage outflow is measured.

## 3. Figures
![Skill vs lead](skill_vs_lead.png)
![Heatmap](heatmap_routing.png)
![Hydrographs](hydrographs.png)
![What-if](what_if_upstream_scale.png)
![Routing vs ridge](learned_operator_vs_ridge_lead2.png)

## 4. Tables
`scores_by_group.csv`, `scores_by_series.csv`, `delta_vs_references_lead2.csv` (against ridge and the E2 hybrid), `monsoon_volume_error.csv`, `monsoon_peaks.csv`, `learned_edge_parameters.json`, `what_if_upstream_scale.csv`.

Main stem, median persistence-NSE, leads 1 / 2 / 3:

| Arm | 2022 | 2025 |
|---|---|---|
| ridge (E1) | 0.41 / 0.45 / 0.40 | 0.30 / 0.44 / 0.40 |
| routing, learned operator | −0.18 / 0.26 / 0.29 | 0.30 / 0.32 / 0.29 |
| (i) fixed pass-through | −0.28 / 0.21 / 0.26 | 0.27 / 0.31 / 0.29 |
| (i) fixed hold | −0.16 / 0.26 / 0.29 | 0.30 / 0.31 / 0.27 |
| (ii) oracle releases in training and test (ORACLE) | −0.18 / 0.39 / 0.54 | 0.33 / 0.43 / 0.49 |
| (iv) learned, true releases at test (ORACLE) | −0.17 / 0.39 / 0.53 | 0.33 / 0.44 / 0.49 |
| with lateral inflow | −0.13 / 0.25 / 0.29 | 0.27 / 0.31 / 0.29 |
| no residual | −0.49 / 0.11 / 0.22 | 0.20 / 0.27 / 0.28 |
| no error correction | −3.68 / −0.66 / −0.13 | 0.31 / 0.45 / 0.41 |
| bare physics | −2.72 / −0.46 / 0.06 | −0.34 / 0.20 / 0.27 |

Headwater scores of the oracle arms are 1.00 by construction (the release is given) and are not a result.

## 5. What this means for the next experiment
- **For E9 (extrapolation):** the routing network responds smoothly and monotonically to larger upstream flows; E9 compares that with ridge, the hybrid and the tree model.
- **The thing to improve is the operator policy,** which needs more than 4 years of release decisions, and the unmeasured barrage withdrawals, which need the FFC barrage records.
- **Data problem:** lag kernels and retention are not identified (kernels flat), which is what four years of mostly pass-through reporting gives. The plan's own risk note applies; the E3 or hybrid model remains the fallback.
