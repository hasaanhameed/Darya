# S2: archived ECMWF rain forecasts with perfect-prognosis training

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question (pre-registered in `docs/PLAN_ROUND3.md`):** E4 found that only *future* observed rain helps clearly, and called that an upper bound. Does a real archived rain **forecast** (ECMWF IFS, issued before the target day) give any of that gain?

**Setup:** Frozen dataset `observations_4950843294d9`. The forecasts exist only from January 2024, so the ridge is trained on ERA5 rain of the target day (years before the test year) and, in the test year, given the IFS forecast of that day (`precipitation_previous_day<lead>`, UTC-day sums, mean over the points upstream of the target). Inputs: rain of the target day and of the target day plus the day before. Forward in time, test years 2025 and 2026, leads 1 to 3. Variants, all the same ridge:
- `forecast`: the IFS forecast in the test year.
- `oracle` (C4): ERA5 rain of the target day in the test year (ceiling).
- `shuffled_forecast` (C5): the forecast shifted by 30 days.
- `climatology` (C6): day-of-year mean rain in the test year.
- `baseline`: no rain inputs.

Bar U: in at least 2 of the 6 headline cells (Jinnah outflow, Chashma outflow, Tarbela inflow × leads 2 and 3; target days 1 July to 30 September), forecast minus baseline has a 95% interval above 0 and is at least +0.03 in **both** years.

Files: `paired_differences.csv`, `verdict.csv`.

## Result: the bar is not met

Only **1 of 6** headline cells passes: Chashma lead 3. The same cell passes for the shuffled forecast and for climatology as well (and for the oracle), so it is not a forecast-rain effect.

Persistence-NSE difference against baseline, July to September (2025 / 2026):

| Series, lead | Forecast | Oracle | Shuffled (C5) | Climatology (C6) |
|---|---|---|---|---|
| Chashma 1 (not a headline cell) | +0.04 / +0.04 | +0.07 / +0.06 | -0.01 / +0.02 | 0.00 / +0.01 |
| Chashma 2 | -0.08 / -0.04 | -0.04 / -0.02 | -0.16 / -0.07 | -0.13 / -0.09 |
| Chashma 3 | **+0.23 / +0.22** | +0.25 / +0.25 | +0.13 / +0.19 | +0.17 / +0.17 |
| Jinnah 1, 2, 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| Tarbela inflow 1, 2, 3 | -0.04 to 0.00 | -0.02 to +0.05 | -0.11 to -0.04 | -0.02 to 0.00 |

## What we found

1. **No result.** H3 is not supported by the pre-registered cells.
2. **The Chashma lead-3 gain is not about rain.** Climatological rain and a shuffled forecast give almost the same gain (+0.17 and +0.13 to +0.19). Adding rain columns changes the fit of the whole ridge, and that is what helps (or hurts) at this lead. A rain "effect" that survives a shuffle is a reminder that a +0.2 swing from a small change to the feature list is noise-sensitivity, not signal. This is the cleanest example in Round 3 of why the controls were registered.
3. **A small, genuine forecast-rain gain at Chashma lead 1 (exploratory, not credited).** The forecast gives +0.04 in both years with intervals above 0 in both (0.010 and 0.013), while the shuffled forecast and climatology give about 0 and the oracle gives +0.06 to +0.07. So the real forecast recovers roughly half of the oracle gain at lead 1. Lead 1 was not a headline cell and the size (0.04) is small.
4. **Jinnah does not move at all** (ridge is about persistence there). **Tarbela inflow gets worse** or stays flat.
5. The oracle itself gains little at Tarbela and Jinnah, so the upper bound on rain input at these nodes is low with this data.

## Limits

- Perfect-prognosis training: the training rain is cleaner than the forecast. A model trained on the real forecast would need years of archived forecasts that do not exist yet.
- The forecasts are one model (ECMWF IFS 0.25 degrees) at 16 points. Rain in the Karakoram and Himalaya is poorly represented by any 0.25-degree model.
- Two test years. The shuffled and climatology variants moving by 0.1 to 0.2 shows how noisy lead-3 Chashma is, so small effects are not resolvable.
