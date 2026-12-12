# E4: Rainfall inputs and leakage tiers

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

## 1. Answer
We asked where in a regulated network rainfall helps a 1–3 day forecast, without leaking future rain. **Real, past rainfall adds a little at the main stem and nothing elsewhere; only knowing future rain (a perfect forecast, an upper bound) helps clearly.**

- **Tier (i), no future rain, the honest setting.** Adding IMERG catchment rain (lags 2–4 days) to the ridge raises main-stem persistence-NSE by +0.02 (2022) and +0.05 (2025) at lead 2, a small gain at Jinnah and Chashma (+0.04 to +0.06 per series, both years). At the headwater and inflow nodes it is neutral to harmful (Tarbela and Mangla inflow −0.04 to −0.12; Tarbela and Warsak outflow −0.02 to −0.13). Rain over the last 2–4 days has little to add to river flow that is already measured upstream and arrives within a day.
- **GloFAS (lag 5 or more) and the Sentinel-1 flood-area summary add nothing.** GloFAS: −0.02 to +0.01 at the main stem. Satellite: 0.00 at the headwaters, +0.01 / −0.06 at the main stem. This agrees with EO-1 (the satellite values arrive at least 3 days late and passes are 4–24 days apart).
- **For the neural hybrid, no rain input helps.** Removing both rain channels, or keeping only incremental or only total-catchment rain, changes the main stem by at most 0.002; boundary inflows lose up to 0.05. Satellite channels change nothing (±0.02). The network does not find signal in rain beyond what ridge already uses.
- **Tier (iii), observed future rain, labelled UPPER BOUND, not a result.** If rain on days T, T+1 and T+2 were known, the main stem would gain +0.04 and +0.13 and the boundary inflows +0.14 and +0.09. This is the ceiling a perfect rain forecast could reach; clear gains (bootstrap above zero in both years) appear at Chashma and Mangla inflow only partly, and Warsak outflow gets worse in 2025.
- **Tier (ii), archived forecasts: not run.** No archive of past rain forecasts (GFS, TIGGE, ECMWF, AIFS) is available here. Downloading them would cost days and a licence check, and the upper bound above suggests the gain would be at most a few hundredths.
- **Not done:** IMERG Early and PMD gauge totals (only IMERG Late is ingested; PMD stops in 2015), temperature and snow covariates (ERA5-Land is not downloaded).

Care about one number: the "headwater +0.35 in 2025" line in the group table for ridge with rain is one series, Mangla outflow (+1.37 in 2025). Its 2025 score is a large negative number for the plain ridge (−2.25), so a huge relative change; it is not a real improvement in forecasting skill.

How sure: the main-stem gain from rain (+0.02 to +0.05) is small, and the bootstrap intervals for ridge-with-rain against ridge exclude zero in only 1 of 14 series-year cells at lead 2 (and 2 are clearly negative). Call it "no clear difference".

## 2. Setup
| | |
|---|---|
| Dataset | `observations_4950843294d9.csv`, sha256 `4950843294d9d6d6…` |
| Config, code | `experiments/configs/E4.toml`; `app/forecast/{tabular,neural_experiment}.py`; `scripts/run_experiment_e4.py` |
| Ridge arms | base inputs; plus catchment rain of the node and its upstream nodes (own lag 2, sum of lags 2–4); plus GloFAS (lags 5, 6); plus Sentinel-1 latest flood area per reach and its age; all three; plus ORACLE future rain |
| Neural arms | the hybrid (ridge plus residual network) with rain and GloFAS channels removed, only incremental rain, only total rain, everything, and plus satellite channels; 3 seeds |
| Folds | held-out 2022 and 2025 |
| Compute | 162 s |
| Command | `python -m scripts.run_experiment_e4` |

## 3. Figures
![Ridge input ablation](ridge_input_ablation_lead2.png)
![Intervals](ridge_gain_intervals_lead2.png)

## 4. Tables
`scores_by_series.csv`, `scores_by_group.csv`, `gain_from_inputs.csv`, `gain_by_group.csv`, `ridge_gain_intervals_lead2.csv`.

Change in persistence-NSE against the same model without the input (monsoon, mean over series and leads):

| Arm | Main stem 2022 | Main stem 2025 | Boundary inflow 2022 | Boundary inflow 2025 |
|---|---|---|---|---|
| ridge + rain | +0.016 | +0.048 | −0.061 | −0.067 |
| ridge + GloFAS | −0.017 | −0.009 | +0.003 | +0.011 |
| ridge + satellite | +0.007 | −0.059 | 0.000 | 0.000 |
| ridge + rain, GloFAS, satellite | −0.002 | −0.054 | −0.062 | −0.082 |
| ridge + rain, ORACLE future rain | **+0.043** | **+0.125** | **+0.140** | **+0.090** |
| hybrid, all inputs vs none | −0.001 | −0.002 | −0.047 | −0.005 |

## 5. What this means for the next experiment
- **Keep rain out of the 1–3 day model for now,** except as an optional main-stem feature. Its value is at longer leads and for rivers without gauges, which this data cannot test.
- **The upper bound says what to buy:** a good 3-day rain forecast is worth up to about +0.1 at the main stem, and that is the only rain product worth the download.
- **Data problem:** rainfall is most informative on the eastern rivers (2025), none of which has a measured gauge.
