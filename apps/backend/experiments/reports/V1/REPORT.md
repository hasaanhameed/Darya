# V1: virtual river stations on the lower Indus

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

Run once on 2026-12-17, after the pass rule was committed (`docs/handovers/virtual-river-stations.md`). Trained on 2014–2021, tested on 2022 and 2023. No settings were changed after the run. The pilot table was reproduced first.

## Answer
**Fail.** Neither main station passes. Four upper gauges (Tarbela, Jinnah, Chashma, Mangla) are not enough to stand in for Guddu and Sukkur in a flood like 2022.

The rule needed the virtual station (SVR) to beat delayed Chashma flow by at least +0.03 NSE in both years, with the two-year interval above 0.

| Station | Gain 2022 | Gain 2023 | Both years (95% interval) | Result |
|---|---|---|---|---|
| Guddu | −0.077 | +0.032 | −0.041 (−0.164 to 0.033) | Fail |
| Sukkur | +0.025 | +0.129 | +0.053 (−0.138 to 0.155) | Fail |

## Part 1: rebuilt from the four upper gauges (NSE, 1 is perfect)
| Station | Year | Virtual station | Chashma, delayed | GloFAS, corrected | GloFAS, raw | Typical error | Highest 10% of days |
|---|---|---|---|---|---|---|---|
| Taunsa | 2022 | 0.67 | 0.69 | 0.62 | 0.66 | 9% | 43% too low |
| Taunsa | 2023 | 0.93 | 0.87 | 0.80 | 0.70 | 7% | 17% too low |
| Guddu | 2022 | 0.58 | 0.66 | 0.54 | 0.44 | 16% | 39% too low |
| Guddu | 2023 | 0.78 | 0.75 | 0.79 | −0.78 | 15% | 28% too low |
| Sukkur | 2022 | 0.39 | 0.37 | 0.34 | 0.32 | 34% | 48% too low |
| Sukkur | 2023 | 0.69 | 0.56 | 0.67 | −1.86 | 18% | 35% too low |
| Kotri | 2022 | −0.41 | −0.34 | −0.32 | −1.00 | 77% | 76% too low |
| Kotri | 2023 | 0.44 | 0.41 | 0.58 | −9.77 | 31% | 49% too low |

It caught 117 of 211 Low-flood days at Taunsa, Guddu and Sukkur, with 4 false ones.

![Virtual stations](virtual_stations.png)

## Part 2: one station hidden, a gauge on both sides (no pass rule)
Averaging the neighbours above and below, with no training, over 2022 and 2023:

| Jinnah | Chashma | Taunsa | Guddu | Sukkur | Khanki | Trimmu | Qadirabad | Islam | Rasul | Sidhnai | Panjnad |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.73 | 0.89 | 0.91 | **0.96** | 0.78 | 0.83 | 0.57 | 0.50 | 0.49 | −0.81 | −0.95 | −3.85 |

At Sukkur, copying Guddu's outflow is better still (0.96).

## What it means
- The handover named this risk before the run: much of the 2022 flood probably joined below Chashma, where the upper gauges cannot see it. This run did not test that cause.
- One missing station on the main Indus can be rebuilt well when the gauges beside it still work. A whole missing stretch cannot. This is why the dashboard's gauge-off simulation hides one gauge at a time.

## Limits
- Two test years. Estimates are for the same day, not forecasts, and peaks come out too low.
- The one-day drop at the 2022 peak is an FFC error, not real: the 31 August row repeats 1 August at Taunsa, Guddu, Sukkur and Kotri (issue #13). It was left in, because the data rules were fixed before the run, so it slightly lowers every 2022 score.

Files: `part1_lower_indus.csv`, `part2_one_station_hidden.csv`. Command: `python -m scripts.run_experiment_v1` (needs `matplotlib`).
