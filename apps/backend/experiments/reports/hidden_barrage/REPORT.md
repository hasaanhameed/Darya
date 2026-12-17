# Hidden barrage: can Darya estimate a river point that has no gauge?

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

Run on 2026-12-17 with `python -m scripts.run_experiment_hidden_barrage` (about 2 minutes). Data: FFC daily flows, 1 Jul–31 Oct, seasons 2014–2018 and 2020–2023 (9 seasons; 2019 is not loaded). Flagged values were dropped, the same as for the forecasts.

## The test
Each FFC barrage that has a gauge upstream **and** downstream is treated as if it had no gauge. All of its readings are hidden. Its daily inflow is rebuilt from the neighbouring gauges only, then compared with the real readings. That makes 12 test points.

- **Baseline:** the upstream gauges' outflow, shifted by the travel time, mixed with the downstream gauge's inflow a few days later. Other branches that join at the downstream gauge are subtracted (e.g. Guddu − Panjnad for Taunsa). The travel times and the mix are fitted on the training seasons.
- **Ridge:** a ridge regression on the same neighbours, 0–6 days before (upstream) and after (downstream).
- **Ridge, upstream only:** the same, without the downstream gauge. It needs no future readings, so it is the only one that could run live.

**Leave one year out:** each season is estimated by a model that never saw it. The 90% range comes from the errors on the other training seasons, in a second leave-one-year-out. Coverage means the share of days whose real reading fell inside that range. A good 90% range covers about 90%.

## Results (per site, whichever of baseline and ridge had the lower typical error; every method in `scores.csv`)
NSE: 1 is perfect, 0 is no better than the season average. Bias and errors are % of the real flow. Peak error is the estimated season peak against the real one (− means too low). High = the 10% highest-flow days, low = the 50% lowest.

| Hidden site | Neighbours (above / below) | Method | NSE | Bias | Typical error (MAPE) | High-flow error | Low-flow error | Peak error, median season | Peak error 2022 | 90% range coverage | Range width |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **Chashma** | Jinnah / Taunsa | ridge | 0.97 | −0% | 7% | 6% | 8% | −4% | −5% | 89% | ±16% |
| **Taunsa** | Chashma / Guddu − Panjnad | baseline | 0.93 | −5% | 8% | 8% | 7% | −6% | −17% | 90% | ±14% |
| **Guddu** | Taunsa + Panjnad / Sukkur | baseline | 0.97 | −1% | 6% | 7% | 6% | +3% | +12% | 91% | ±13% |
| **Sukkur** | Guddu / Kotri | ridge | 0.98 | −1% | 7% | 6% | 9% | −3% | −5% | 91% | ±12% |
| Jinnah | Tarbela + Nowshera / Chashma | ridge | 0.92 | −1% | 11% | 10% | 13% | −6% | +15% | 86% | ±23% |
| Khanki* | Marala / Qadirabad | ridge | 0.92 | −2% | 16% | 13% | 20% | −10% | −29% | 90% | ±33% |
| Panjnad | Trimmu + Sidhnai + Islam / Guddu − Taunsa | ridge | 0.80 | −5% | 26% | 19% | 30% | −6% | −3% | 90% | ±56% |
| Qadirabad | Marala / Trimmu − Rasul | ridge | 0.72 | −8% | 20% | 23% | 21% | −11% | −59% | 90% | ±44% |
| Trimmu | Rasul + Qadirabad / Panjnad − Sidhnai − Islam | ridge | 0.66 | −11% | 27% | 23% | 31% | −11% | −38% | 88% | ±56% |
| Rasul | Mangla / Trimmu − Qadirabad | ridge | 0.49 | −1% | 27% | 23% | 37% | +5% | +19% | 89% | ±60% |
| Sidhnai | Balloki / Panjnad − Trimmu − Islam | ridge | 0.48 | −4% | 29% | 28% | 40% | −10% | +11% | 90% | ±42% |
| Islam | Sulemanki / Panjnad − Trimmu − Sidhnai | ridge | 0.23 | −44% | 70% | 68% | 92% | −34% | −19% | 94% | unusable |

\* Khanki has readings only from 2018 on. Range width is half the width of the 90% range, as a median % of the estimate.

**Live version (upstream only):** NSE 0.98 at Sukkur, 0.94 at Chashma, 0.85 at Taunsa and Guddu. It misses peaks by more (median −3% at Sukkur, −8% to −19% at the other three) and its ranges are wider at Chashma, Taunsa and Guddu (±21–29%).

![Taunsa, Guddu and Sukkur in 2022, each with its gauge hidden](main_indus_2022.png)

## Where it holds and where it breaks
**Defensible: the main Indus from Chashma to Sukkur.** The typical daily error is 6–8%, bias stays within ±5%, and high and low flows are equally good. The 90% ranges covered 89–91% of days, so they are honest. Jinnah is close behind, at 11%.

**Where it breaks, and why.** These are the three limits Ali named, and each shows up in a different place:

1. **Side streams with no data.** In 2022 Taunsa peaked at 622,000 cfs, higher than Chashma's 526,000 cfs upstream of it. Some of that water likely joined between the two barrages, from west-bank streams and hill torrents that no gauge in this dataset records. No method can see that water, so every one is too low at Taunsa's 2022 peak (−17% to −46%). The figure shows the ridge stuck near 350,000 cfs through mid-August, while the real flow reached 450,000–620,000 cfs.
2. **Flood water spilling onto the floodplain.** Between Taunsa and Guddu the reverse happens. In 2022 Guddu peaked at 558,000 cfs, below Taunsa's 622,000 cfs, because water left the river channel and was flattened out. The baseline, which adds Taunsa's flow to Panjnad's, overestimates Guddu's 2022 peak by 12%. Jinnah's 2022 peak is too high in the same way (+6% to +33%).
3. **Canal withdrawals that aren't recorded.** On the Punjab tributaries (Qadirabad, Trimmu, Rasul, Sidhnai, Islam, Panjnad), barrages and link canals move a large share of the water. At Panjnad, Trimmu, Rasul and Sidhnai the error is worst on **low-flow days**, when diversions make up most of the flow: 30–40%, against 19–28% on high-flow days. Islam, which sends most of its water into canals, is off by 92% on low-flow days. Qadirabad is the exception, about equally bad on both. These sites also join several branches at once, so the downstream gauge is a sum that has to be taken apart. The ranges are still honest (88–91% coverage), but they are ±40–60% wide, or worse. That is too wide to be useful.

**Also note**
- The baseline and full ridge read the downstream gauge up to 6 days **later**. So they rebuild past flows, and the estimate for a day is only ready a few days after it. The upstream-only ridge is the live version.
- In a big flood, ranges built from normal years are too narrow at the peak. In Taunsa's August 2022 the real flow sat above the range.
- 9 seasons, one big flood (2022). The FFC row for 31 Aug 2022 that was copied by mistake (ADR-057) is still in the database and was kept here, so it is the dip around 1 Sep in the figure.

## The claim for the committee
**"When we hide a main-Indus barrage gauge (Chashma, Taunsa, Guddu or Sukkur) and rebuild its flow from the gauges above and below, the daily error is 6–8% in seasons the model never saw. The 90% range held the real reading on about 90% of days. So we can defend ranged estimates at ungauged points between gauges on the main Indus. On the canal-heavy Punjab tributaries, and in flood peaks with ungauged side inflow or floodplain spill, the error grows, and Darya shows a wider range there or no estimate at all."**
