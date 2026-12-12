# R6: reservoir-operation physics (full-pool switch)

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** a full dam must pass its inflow. If the last known level is within a margin of full pool (Tarbela 1,550 ft, Mangla 1,242 ft), replace the ridge's outflow forecast with its inflow forecast. Margin (1, 2 or 5 ft) chosen per dam on 2024; control `random_switch` switches the same number of rows at random days. Grid D: Tarbela and Mangla outflow, leads 1, 2, 3, 7, 1 July to 30 September. Files: `paired_differences.csv`, `verdict.csv`.

**Check of the physics first:** the levels confirm the full-pool values (Tarbela tops out at exactly 1,550 ft every year). On days within 2 ft of full, median outflow / inflow is **1.00** at both dams, against 0.88 (Tarbela) and 0.36 (Mangla) on other July to September days. The rule is real in the data.

## Result: no cell passes

| Variant | Cells passing (of 8) | Clearly worse |
|---|---|---|
| full_pool_switch (margins: Tarbela 2 ft, Mangla 1 ft) | 0 | 0 |
| random_switch (control) | 0 | several |

Tarbela outflow, switch minus ridge (2025 / 2026): lead 1 -0.09 / -0.18, lead 2 -0.01 / -0.02, lead 3 +0.02 / +0.07, lead 7 +0.03 / +0.12 (intervals cross 0). Mangla: exactly 0; Mangla was near full pool only in October 2025, outside the window.

## What we found

1. **The rule holds, but it does not help the forecast.** At short leads the ridge already sees the last outflow, which near full pool already equals the inflow; replacing it with the (noisier) inflow forecast adds that forecast's error. At leads 3 and 7 the switch helps a little, but not reliably.
2. R5C explains why: the kernel ridge, which learns the switch smoothly from the level and the inflow, gains at Tarbela outflow leads 3 and 7 where this hard rule does not. A hand-set switch is too blunt; a learned smooth one works.
