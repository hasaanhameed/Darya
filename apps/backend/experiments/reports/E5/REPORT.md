# E5: Gauge-outage robustness

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked whether Darya can keep forecasting when upstream gauges go dark, as Nowshera did at the 2010 peak. **A model that is not prepared for it collapses; two simple remedies keep most of the skill.**

- **The plain ridge fails the moment a gauge goes missing.** With one upstream gauge dark, its persistence-NSE at lead 2 drops from 0.45 to −0.19 at Chashma (2022) and from 0.33 to −0.08 at Jinnah (2025), and with all upstream gauges dark it is −2.4 (Chashma 2022). Missing values are silently replaced by the average, which is worse than carrying yesterday's flow forward.
- **Estimating the dark gauge from the others first ("fill-first") works best.** With one gauge lost it keeps 0.30–0.42 (against 0.44–0.54 with none lost); with three lost it keeps 0.02–0.30; with every upstream gauge lost it is about 0.0–0.12, above persistence-like behaviour and far above the plain model.
- **Training with random gauges hidden ("node dropout", plus a "was missing" flag) is close behind** (0.25–0.37 with one lost, −0.26 to 0.27 with three or more lost). It costs a little accuracy when nothing is missing (0.38–0.48 against 0.44–0.54).
- **Rain and GloFAS inputs make a model fragile if they are not guarded.** A ridge trained with rain and GloFAS features and then deprived of them drops from 0.46 to 0.06 at Jinnah in 2022 and from 0.50 to −0.93 at Chashma in 2022, but hardly changes in 2025 (0.38 to 0.32, 0.58 to 0.52).
- **Losing Tarbela hurts most.** Ranked on the supplementary years only, the order of most harmful single outages is Tarbela, Warsak, Ghazi Barotha for Jinnah, and Tarbela, Ghazi Barotha, Warsak, Jinnah for Chashma. Ordered this way the plain model falls faster than with random outages.

How sure: only the two main-stem series have measured upstream gauges, each with about 90 monsoon days per year. The collapse of the plain model and the rescue by fill-first and dropout are large and the same in both years; the ranking between fill-first and dropout (0.05–0.15 apart) is not tested for significance. This used ridge models, not the graph networks the plan describes: the graph models of E2, E3 and E8 were not better than ridge, so the more complicated machinery was not run through outages. The plan's extension of masked neighbour messages to missing gauges is therefore **not tested**.

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config, code | `experiments/configs/E5.toml`; `app/forecast/outage.py`; `scripts/run_experiment_e5.py` |
| Scored series | Jinnah and Chashma outflow (the others have no measured upstream; a series at a dark node has no last known value to forecast from) |
| Outage sets | the measured nodes upstream: Tarbela, Ghazi Barotha, Warsak for Jinnah, plus Jinnah for Chashma. One at a time; random sets of 2 or more (5 draws each); "most informative first" order ranked on 2023, 2024, 2026 only |
| Methods | plain ridge; node-dropout ridge (3 copies at 40% per node plus one copy per node); fill-first ridge (hidden features regressed on the visible ones) |
| Penalties | the E1 ridge penalties (chosen on supplementary years) |
| Seeds | one dropout seed (0) and fixed random outage draws; ridge is deterministic |
| Compute | 15 s |
| Command | `python -m scripts.run_experiment_e5` |

## 3. Figures
![Degradation curves](degradation_curves.png)

## 4. Tables
`outage_scores.csv` (every scenario, lead, year and method), `degradation_curves.csv`, `informative_order_from_supplementary_years.json`.

Persistence-NSE at lead 2, monsoon, mean over scenarios:

| Series, year | Gauges lost | plain | node dropout | fill-first |
|---|---|---|---|---|
| Chashma 2022 | 0 | 0.45 | 0.38 | 0.45 |
| Chashma 2022 | 1 | −0.19 | 0.25 | 0.33 |
| Chashma 2022 | 3 (random) | −1.12 | 0.03 | 0.12 |
| Chashma 2025 | 0 | 0.54 | 0.48 | 0.54 |
| Chashma 2025 | 1 | 0.03 | 0.37 | 0.42 |
| Chashma 2025 | 3 (random) | −0.31 | 0.27 | 0.30 |
| Jinnah 2022 | 0 | 0.44 | 0.41 | 0.44 |
| Jinnah 2022 | 1 | 0.01 | 0.27 | 0.30 |
| Jinnah 2025 | 0 | 0.33 | 0.38 | 0.33 |
| Jinnah 2025 | 1 | −0.08 | 0.26 | 0.26 |

## 5. What this means for the next experiment
- **For the operational design:** Darya should never feed a missing gauge to a model as "average". Fill from neighbours, or train with outages. Both are cheap.
- **Not tested:** a graph model that infers a dark node from its neighbours' messages. Since topology gave no gain in E3, this should wait for more gauged nodes.
- **Data problem:** only two series can be tested, in two seasons; the headwater nodes have no upstream gauges at all.
