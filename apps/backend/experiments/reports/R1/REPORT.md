# R1: online learning (refit the ridge every week)

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`):** a real system would refit as the season goes on. Does refitting the ridge every 7 days on everything known at the issue time (including the earlier part of the test year) beat the yearly forward fit?

**Setup:** frozen dataset `observations_4950843294d9`; test years 2025 and 2026; leads 1, 3, 7, 14; penalty fixed at the yearly forward choice. Variants: `refit_weekly`; `refit_weekly_decay` (rows weighted by half-life 365 days); control `refit_weekly_shuffled` (the current year's targets shuffled). Grid G: Tarbela inflow, Jinnah, Chashma × leads 1, 3, 7, 14, 1 May to 30 September; a cell passes at +0.03 (leads 1, 3) or +0.05 (7, 14) with the interval above 0 in both years. Bar U: 2 cells. Files: `paired_differences.csv`, `verdict.csv`.

## Result: no cell passes

| Variant | Cells passing (of 12) | Clearly worse |
|---|---|---|
| refit_weekly | 0 | 0 |
| refit_weekly_decay | 0 | 0 |
| refit_weekly_shuffled (control) | 0 | 8 |

`refit_weekly` minus the yearly ridge lies between -0.033 and +0.039 in every grid cell. At Chashma it is +0.01 to +0.04 with intervals above 0 at lead 1 (both years) and lead 7 (both years), but below the +0.03 and +0.05 minimums. Down-weighting old data makes things worse (Jinnah lead 14: -0.10 / -0.11). The shuffled control is far worse, which confirms the refits do use the current year's rows.

## What we found

1. **Refitting during the season adds almost nothing.** The months of the test year before May carry little information about May to September; what the model needs is more *monsoons*, not more days.
2. **Recent data is not more relevant than old data.** Down-weighting old rows hurts, so there is no sign of a drifting regime the ridge would need to follow.
3. For a live system this is reassuring: a yearly refit is enough, and a weekly refit is a safe, small improvement at Chashma (+0.02).
