# N2: sensitivity to the WAPDA publication time

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question:** All earlier scores assume the WAPDA sheet for day D is public by 08:00 PKT on D+1. That time is unverified. How much skill is lost if the sheet arrives one or two days later?

**Setup:** The same cross-validated folds as E1 (test years 2022 and 2025, 30-day purge, supplementary years only for the ridge penalty). Dataset `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6...`. Models: persistence, ridge and peak-weighted ridge. For "lag 2" and "lag 3" every WAPDA input (outflow, inflow, level) and the last known value are shifted back one or two extra days. Rain, GloFAS and Sentinel-1 are not used here. Config `experiments/configs/N2.toml`, run `python -m scripts.run_experiment_n2` (41 s; one checkpoint per lag).

Two ways to score a late-sheet model, monsoon days only, persistence-NSE:
- **Own base:** against persistence that is *also* late. Asks "does the model still add something over the same stale information?"
- **Against lag-1 persistence:** against "yesterday's flow" as it would be known with a timely sheet. Asks "is the late model still as good as simply having the data on time?" This is the honest measure of what delay costs.

## Result (peak-weighted ridge, main stem, persistence-NSE)

| Lead | Lag (days) | Own base 2022 | Own base 2025 | vs lag-1 persistence 2022 | vs lag-1 persistence 2025 |
|---|---|---|---|---|---|
| 1 | 1 (assumed) | 0.42 | 0.39 | 0.42 | 0.39 |
| 1 | 2 | 0.39 | 0.45 | -0.70 | -0.25 |
| 1 | 3 | 0.24 | 0.34 | -2.75 | -1.27 |
| 2 | 1 (assumed) | 0.52 | 0.47 | 0.52 | 0.47 |
| 2 | 2 | 0.24 | 0.34 | -0.23 | 0.00 |
| 2 | 3 | 0.22 | 0.29 | -0.73 | -0.36 |
| 3 | 1 (assumed) | 0.33 | 0.34 | 0.33 | 0.34 |
| 3 | 2 | 0.23 | 0.32 | 0.06 | 0.14 |
| 3 | 3 | 0.23 | 0.32 | -0.10 | 0.02 |

Plain ridge gives the same picture (`skill_by_group.csv`, all groups and models). Delay cost with 95% block-bootstrap intervals, per series, lead, year: `delay_cost_confidence_intervals.csv` (the skill change from lag 1 to lag 2 or 3, same scoring base).

## What we found

- **A late sheet costs real accuracy, and the cost is largest at the shortest lead.** At lead 1 a sheet one day late makes the main-stem forecast worse than timely persistence (-0.70 and -0.25), because the forecast now reaches two days past the last known value. With a two-day delay it is far worse (-2.75, -1.27).
- **Significance:** for the main stem, all 24 comparisons (2 series x 3 leads x 2 years x 2 lags, for each of ridge and peak-weighted ridge) have a bootstrap interval entirely below zero, in both 2022 and 2025. Headwaters: 33 of 36 (peak-weighted) and 31 of 36 (ridge). Boundary inflows: 15 of 24 and 18 of 24, mostly at lead 1. Only 1 of 168 comparisons (a ridge headwater series) was significantly better when late; it is a chance result.
- **The model still adds value over equally stale persistence.** The "own base" columns stay positive (0.22 to 0.45 on the main stem), so the ridge is not wasted when the data is late. It just cannot recover the information the delay removes.
- **By lead 3 the delay matters least.** A one-day delay at lead 3 still beats timely persistence (0.06 and 0.14), because persistence is weak at lead 3 and the ridge relies on upstream flows that are themselves a day or two old.
- **The main-stem skill that survives a two-day delay is about 0.22 to 0.34 (own base),** close to the forward-in-time skill from N3 (0.23 at lead 2). So the assumption "08:00 next day" and "no earlier years of training" cost a similar amount.

## What this means

The publication time is a first-order assumption, not a detail. If WAPDA sheets come out the same day, the round-1 results hold. If they come out a day late, a 1-day lead forecast is no better than waiting. Verifying the real publication time (and logging it in `ingested_at`) is now worth more than any model change. The dashboard should show the age of the last WAPDA value next to each forecast.

## Limits

- Two test years of about 90 monsoon days. Intervals are wide for individual series.
- Only WAPDA inputs are delayed. If the late sheet arrives together with others (rain, GloFAS), the effect on those inputs is not modelled; they are not used in this experiment.
- A delay of 1 or 2 days is assumed constant. A real publication pattern with random delays would sit between the lags shown.
- The ridge penalty was chosen with the same supplementary-year rule at every lag.
