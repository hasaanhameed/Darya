# R7: physics-based hydrology (HBV-type snow and glacier model with ensemble streamflow prediction)

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** can a calibrated conceptual model of snow, glacier and soil add what 2.5 years of gauge data cannot teach a statistical model?

**Model.** One per headwater catchment (upper Indus → Tarbela inflow, Jhelum → Mangla inflow, Kabul → Warsak outflow). Weather: ERA5 from Open-Meteo (ADR-047) at the catchment's 5 or 6 fixed points, now from 2000. Temperature is moved to sea level with each point's elevation, then to five equal-area bands (fixed elevations per catchment, set before calibration) at -6.5 °C/km. Per band: degree-day snowpack, glacier melt above 4,500 m once snow is gone, and a soil store; then fast and slow linear reservoirs. 9 parameters, calibrated per test year on gauge flows before that year (30-day purge) by differential evolution on KGE. **Forecast:** state from real weather up to T-5; from T-4 one run per earlier year's weather (2000 to the year before the issue day; ensemble median). Variants: `hbv_esp` alone (scaled to the last observation), `ridge_plus_hbv` (the ridge plus the HBV log change), control `ridge_plus_hbv_placebo` (the same column from a year earlier). Grid H, May to September. Files: `paired_differences.csv`, `verdict.csv`, `persistence_nse.csv`, `calibration.json`.

## Result: no cell passes; the physics simulates the season well but does not forecast changes

**Simulation quality (KGE of the continuous run against the gauges):**

| Series | Fit years (2025 / 2026 fit) | Unseen test year 2025 | Unseen test year 2026 |
|---|---|---|---|
| Tarbela inflow | 0.93 / 0.94 | **0.84** | **0.85** |
| Mangla inflow | 0.85 / 0.82 | 0.32 | 0.80 |
| Warsak outflow | 0.91 / 0.90 | 0.72 | 0.70 |

**Forecast skill (persistence-NSE, May to September, 2025 / 2026):**

| Cell | Ridge | hbv_esp alone | ridge_plus_hbv | placebo |
|---|---|---|---|---|
| Tarbela inflow lead 14 | 0.42 / 0.58 | 0.12 / -0.36 | 0.34 / 0.48 | 0.35 / 0.50 |
| Tarbela inflow lead 7 | 0.31 / 0.39 | 0.06 / -0.25 | 0.21 / 0.26 | 0.21 / 0.28 |
| Mangla inflow lead 3 | 0.07 / 0.08 | 0.05 / -0.03 | 0.13 / 0.16 | 0.07 / 0.08 |
| Warsak outflow lead 14 | 0.21 / 0.50 | -0.22 / -0.26 | 0.28 / 0.50 | 0.17 / 0.57 |

0 of 9 cells pass for every variant. Bar N's extra condition also fails: `hbv_esp` alone at Tarbela lead 14 is +0.12 in 2025 but -0.36 in 2026.

## What we found

1. **The physics works as a simulator.** Driven only by weather from 16 points, a 9-parameter model reproduces Tarbela's inflow with KGE 0.84 to 0.85 in years it never saw. Snow and glacier melt explain the season.
2. **It does not forecast day-to-day changes.** At T-4 the model has to use climatological weather, and the timing of melt pulses and storms in the next 1 to 2 weeks is weather, not state. The last observed flow already carries the state, so persistence-based models win.
3. **Adding the HBV column hurts Tarbela, and the placebo hurts equally** (-0.07 to -0.16). The loss comes from the extra column, not the physics. **Known flaw, stated:** the ridge's penalty is chosen on 2023 and 2024, years inside the HBV calibration period, so there the column looks better than it is. A cleaner design would recalibrate HBV for each penalty-choice year. It would not rescue the result, because `hbv_esp` alone is weak.
4. **Small Mangla gain:** `ridge_plus_hbv` +0.07 / +0.08 at lead 3 (2026 interval above 0, 2025 crosses 0); the placebo gives 0. Exploratory only.
