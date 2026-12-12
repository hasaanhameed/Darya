# R5C: kernel ridge confirmed on years not used before

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`, amendment 1, after R5 and before this run):** R5's kernel ridge (RBF kernel on the default ridge inputs) was positive at every main-stem cell and at Tarbela outflow in 2025 and 2026, but those cells were found by looking. Do they hold on years not used as test years in Rounds 3 to 6?

**Checks:** (1) **2024 forward in time**: fitted on July 2022 to November 2023 only (about 1.4 years), penalty and kernel width chosen on 2023. (2) **2022, original cross-validation** (ADR-033): fitted on the other years, 30-day purge. **Six cells named in advance:** Chashma lead 1, Jinnah leads 1 and 14, Tarbela outflow leads 3, 7, 14; May to September. **Confirmed** if at least 3 of 6 pass (+0.03 at leads 1 and 3, +0.05 at 7 and 14, interval above 0) in **both** checks, and none is clearly worse in either. Files: `paired_differences.csv`, `verdict.csv`.

## Result: confirmed (3 of 6 cells, none worse)

| Cell | 2022 (cross-validated) | 2024 (forward) | Passes |
|---|---|---|---|
| Chashma lead 1 | +0.19 (0.06 to 0.28) | +0.14 (0.04 to 0.21) | yes |
| Jinnah lead 1 | -0.02 (-0.19 to 0.10) | +0.13 (0.08 to 0.18) | no |
| Jinnah lead 14 | -0.13 (-0.49 to 0.23) | +0.23 (-0.17 to 0.57) | no |
| Tarbela outflow lead 3 | +0.15 (0.06 to 0.27) | +0.05 (0.02 to 0.09) | yes |
| Tarbela outflow lead 7 | +0.22 (0.09 to 0.30) | +0.13 (0.02 to 0.32) | yes |
| Tarbela outflow lead 14 | +0.11 (-0.05 to 0.22) | +0.09 (-0.17 to 0.28) | no |

Together with R5, **Chashma lead 1 and Tarbela outflow leads 3 and 7 improve with intervals above 0 in four separate years** (2022, 2024, 2025, 2026). Kernel ridge minus ridge, persistence-NSE:

| Cell | 2022 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Chashma lead 1 | +0.19 | +0.14 | +0.35 | +0.36 |
| Tarbela outflow lead 3 | +0.15 | +0.05 | +0.09 | +0.12 |
| Tarbela outflow lead 7 | +0.22 | +0.13 | +0.24 | +0.35 |

## Where the gain comes from (mechanism)

Share of kernel ridge's squared-error reduction by condition on the issue day, May to September:

- **Chashma lead 1, by last known flow:** days above 300,000 cfs (flood flows; 13 to 21% of days) give **65%, 80%, 72% and 65%** of the gain in 2022, 2024, 2025 and 2026. The kernel model is better exactly where it matters.
- **Tarbela outflow lead 7, by reservoir level:** days with the level above 1,520 ft (the last 30 ft before full pool at 1,550 ft) give 66%, 32%, 88% and 71% of the gain. Near full pool the operator must spill, so the release depends nonlinearly on level and inflow; a linear ridge cannot represent that switch.

## What this means

1. **First confirmed positive result of Rounds 3 to 6.** A smooth nonlinear model learns the regulated, high-flow behaviour that the linear ridge misses, using the same inputs and the same 2.5 years. Earlier nonlinear attempts (LightGBM in E1, neural networks in E2) did not, because trees cannot extrapolate and networks need more data; the RBF kernel with a penalty chosen forward in time sits in between.
2. **Not everywhere.** Jinnah is not confirmed (2022 is negative), Tarbela inflow does not gain, and kernel ridge is unsafe at Mangla (R5: large losses where releases are flat). A system would use kernel ridge only at Chashma and Tarbela outflow.
3. **Novelty.** Useful and robust, moderately novel: the finding "regulation and flood-level nonlinearity on a data-poor regulated river are learnable by a kernel model, confirmed on four years and concentrated on flood days" is publishable as a result within the write-up; it is not a new method.
