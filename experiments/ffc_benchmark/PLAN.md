# FFC flood-season benchmark: plan written before the run (16 Dec 2026)

*Research prototype, not an official flood-warning service.* Every bet below has its target and pass bar fixed here, and this file is committed before any model is run. Every result is reported, pass or fail.

## Shared set-up
- **Data:** `ffc_daily_flows` (cache `ffc_daily_flows_clean.csv`, flagged values dropped): 19 nodes, July to October of 2014-2018 and 2020-2023 (9 seasons). GloFAS v4.0 and Sentinel-1 from the dev database (`extract_inputs.py`); GloFAS starts in 2015, so GloFAS bets use 8 seasons.
- **Availability assumption:** an FFC value for day d is known on the morning of day d+1, like WAPDA. FFC publishes these readings daily in season; our copies come from the annual reports. This is an assumption, not a recorded decision.
- **Forecast set-up:** issue on the morning of day t; the newest input is day t-1. Lead k means the target is day t-1+k. Leads 1, 2, 3 and 5.
- **Folds:** leave one season out (train on 8, test on the 9th), all 9 seasons pooled.
- **Skill:** persistence skill pNSE = 1 - SSE(model) / SSE(persistence) on the same test days (0 = as good as "the flow stays the same").
- **Uncertainty:** 95% block bootstrap (10-day blocks, 1000 resamples) on pooled differences. "Clearly better" means the interval is above 0.
- **Models:** ridge regression on log flows (own lags t-1..t-7, day of season), the same plus upstream flows (river graph, `river_edges.csv`), kernel ridge on the graph inputs. Penalties chosen on the training seasons only.

## The bets
| # | Question | Target | Pass bar (written before the run) |
|---|---|---|---|
| 1 | **19-node benchmark.** Do upstream flows (the river graph) beat each node's own history? | Inflow at all 19 nodes, leads 1, 2, 3, 5 | Graph ridge clearly better than own-lag ridge at lead 2 in at least half of the nodes that have an upstream node |
| 2 | **Downstream barrages with travel times.** Can Taunsa, Guddu, Sukkur and Kotri be forecast 2-5 days ahead from upstream flows? | Inflow at the 4 barrages, scored on rising-limb days (flow rising more than 5% over the last known day) and peak days (top 10% of each node's flows) | Rising-limb pNSE at least +0.20 at lead 2, interval above 0, at 3 of the 4 barrages |
| 3 | **Travel times.** Do measured lags match the published ones? | Lag that best matches day-to-day changes upstream and downstream, per main-stem reach | Within 1 day of the published value at 4 of the 6 reaches with a published time |
| 4 | **Flood-onset warning.** Does a 2-day forecast warn of crossing the FFC Low threshold? | Onset = first day of a run at or above the site's Low threshold. Warning = lead-2 forecast at or above it | Hit rate at least 50% and false-alarm ratio at most 50%, pooled over sites |
| 5 | **GloFAS correction.** Does adding GloFAS to the ridge help? | Inflow at 19 nodes, lead 3. Realistic: GloFAS up to day t-1. Upper bound (oracle): GloFAS on the target day, as a perfect GloFAS forecast would show | Realistic version clearly better than ridge without GloFAS at at least half of the nodes |
| 6 | **Sentinel-1 water area as a flood gauge.** Does water area tell flood days apart? | For each reach with a pass on a flood-season day in 2022-2023: is the downstream node at or above its Low threshold that day? | Rank skill (AUC) at least 0.75 at at least half of the reaches with both classes present |
| 7 | **Dam releases.** Can outflow at Tarbela, Mangla and Chashma be predicted from inflows and level? | Outflow, leads 1-3 | pNSE at least +0.10 at lead 1, interval above 0, at 2 of the 3 dams |
| 8 | **Calibrated intervals.** Can 80% intervals cover 80% of flood days? (The current system covers 55-62%.) | Graph ridge, leads 1-2; flood days = at or above the Low threshold | A method covers 75-85% of flood days at both leads with a mean width at most 1.5 times the plain interval |

Interval methods in bet 8: (a) plain: residual quantiles from the training seasons; (b) flow-dependent: separate residual quantiles for flood and normal days of the training seasons; (c) adaptive conformal: the plain interval widened or narrowed day by day from errors already known at issue time.

## Deliverable regardless of the bets
A 19-node Indus flood-season benchmark: the panel (`benchmark_panel.csv` is not committed; it is rebuilt from the database), a leaderboard of every model at every node and lead, and the travel-time table. Results go to `REPORT.md` in this folder.
