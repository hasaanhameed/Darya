# N3: strict forward-in-time evaluation

**Question:** How much do the cross-validated scores (which train on later years too, ADR-033) flatter real-time skill?

**Setup:** Test years 2024, 2025 and 2026 (2022 has no earlier measured year; 2023 has only half a year before it). In the forward scheme a model is fitted only on years before the test year, with the same 30-day purge. The ridge penalty is chosen on earlier supplementary years only. The cross-validated scheme is the E1/E9 protocol for the same years. Models: persistence, ridge, peak-weighted ridge. Config `experiments/configs/N3.toml`, run `python -m scripts.run_experiment_n3`.

**Training rows available (median over series and leads, forward scheme):** 241 for 2024, 570 for 2025, 933 for 2026.

## Result (monsoon, persistence-NSE, mean over test years 2024-2026)

| Model | Group | Lead | Cross-validated | Forward | Optimism |
|---|---|---|---|---|---|
| ridge | main stem | 1 / 2 / 3 | 0.27 / 0.36 / 0.29 | 0.07 / 0.23 / 0.09 | 0.20 / 0.13 / 0.21 |
| ridge | boundary inflow | 1 / 2 / 3 | 0.10 / 0.16 / 0.20 | 0.08 / 0.14 / 0.15 | 0.02 / 0.02 / 0.06 |
| ridge | headwater | 1 / 2 / 3 | 0.00 / -0.16 / -0.28 | 0.03 / 0.01 / 0.00 | -0.02 / -0.17 / -0.29 |
| peak-weighted ridge | main stem | 1 / 2 / 3 | 0.33 / 0.40 / 0.29 | 0.09 / 0.23 / 0.18 | 0.25 / 0.16 / 0.11 |
| peak-weighted ridge | boundary inflow | 1 / 2 / 3 | 0.12 / 0.18 / 0.23 | 0.10 / 0.14 / 0.17 | 0.02 / 0.04 / 0.06 |

Optimism is cross-validated minus forward; a positive value means the cross-validated score was too high. Full tables: `optimism_by_group.csv`, `scores_by_group.csv`, `scores_by_series.csv`.

## What we found

- **Main stem: about 0.1-0.25 of the cross-validated skill is not there in real time.** Lead 2 falls from about 0.36 to 0.23. At leads 1 and 3 the forward score is close to persistence (0.07-0.09 for plain ridge). The ridge result still beats persistence at lead 2, but the "about 0.4" headline of E1 is an upper bound.
- **Boundary inflows lose little** (0.02-0.06): their skill comes from the season and a short own history, which a few earlier years already cover.
- **Headwaters look better forward only because the cross-validated 2025 fold is a known failure** (Mangla outflow held flat in 2025, E1). Forward, ridge stays near persistence (0.00-0.03). Treat the negative optimism there as the Mangla artefact, not a gain.
- **Peak weighting keeps its edge at lead 2-3 on the main stem** (forward 0.23 / 0.18 vs 0.23 / 0.09 for plain ridge), but it is not a clear win at lead 1.
- **Skill grows with the amount of earlier data:** 2024 (241 training rows) is near zero for the main stem at lead 1, 2026 (933 rows) is the best forward year. This matches the E10 learning curve, which plateaus only after 2-3 years.

## Limits

- Three test years, each with a different amount of training data, so the forward numbers are not directly comparable year to year.
- 2022, the year with the High-category days, cannot be scored forward. No claim about floods can come from this run.
- No bootstrap intervals were computed. With 90 monsoon days per year the differences of 0.1 or less should not be read as significant.
- Same frozen dataset as E1 (`observations_4950843294d9`).
