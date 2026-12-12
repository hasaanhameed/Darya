# N4: dam release prediction (hurdle model)

*Darya is a research prototype and decision-support tool, not an official flood-warning service. Every number describes past data only.*

**Question:** E8 showed that the dam release decision is the weak link. Can a hurdle model ("will the release move? if so, by how much?") predict it better than "hold the last release"?

**Setup:** Dataset `observations_4950843294d9.csv` (sha256 `4950843294d9d6d6...`). Targets: the three dam outflows (Tarbela, Warsak, Mangla), leads 1 to 3. A "move" is a change of more than 0.10 in log1p(flow) (about 10%), fixed before any result was seen; 0.05 and 0.20 are sensitivity runs. Stage 1 is a ridge-penalised logistic model for the move, stage 2 is a ridge on the moved days only. The forecast is either the expected change (`hurdle_expected`) or a hard rule: hold unless the move probability is above 0.5 (`hurdle_hard`). The penalty is chosen on supplementary years only (as in E1). Compared with: hold the last release (persistence), damped trend, ridge, peak-weighted ridge. Two schemes: cross-validated (test 2022, 2025, as in E1) and forward in time (test 2024, 2025, 2026, as in N3). Monsoon days, persistence-NSE against "hold"; 95% block-bootstrap intervals. Code `app/forecast/release_hurdle.py`, config `experiments/configs/N4.toml`, run `python -m scripts.run_experiment_n4` (133 s, checkpoints in `experiments/runs/N4/`).

## Result (cross-validated, persistence-NSE against "hold", leads 1 / 2 / 3)

| Series | Year | hurdle expected | hurdle hard | ridge | peak-weighted ridge |
|---|---|---|---|---|---|
| Tarbela outflow | 2022 | 0.06 / 0.08 / 0.16 | 0.00 / 0.00 / 0.16 | 0.06 / 0.09 / 0.12 | 0.07 / 0.16 / 0.18 |
| Tarbela outflow | 2025 | 0.10 / 0.17 / 0.22 | 0.00 / 0.22 / 0.30 | 0.06 / 0.10 / 0.19 | 0.07 / 0.12 / 0.22 |
| Warsak outflow | 2022 | 0.02 / 0.03 / 0.07 | 0.00 / 0.05 / 0.06 | 0.00 / 0.02 / 0.09 | 0.03 / 0.03 / 0.08 |
| Warsak outflow | 2025 | 0.02 / 0.08 / 0.15 | 0.00 / 0.00 / 0.02 | 0.07 / 0.14 / 0.21 | 0.07 / 0.11 / 0.17 |
| Mangla outflow | 2022 | 0.02 / 0.03 / 0.03 | 0.00 / 0.00 / 0.00 | -0.01 / -0.03 / -0.10 | 0.06 / 0.09 / 0.02 |
| Mangla outflow | 2025 | -0.07 / -0.33 / -0.74 | 0.00 / 0.00 / 0.00 | -0.39 / -2.24 / -3.81 | -0.84 / -3.18 / -5.81 |

Forward-in-time scores follow the same pattern (`pnse_by_series.csv`). Intervals: `intervals_vs_hold_cv.csv`, `intervals_vs_hold_forward.csv`. Can the move itself be predicted? `change_event_scores.csv` (AUC of the stage-1 probability against the plain "the release changed yesterday" signal, and Brier skill against the training base rate).

Count of series x lead x year comparisons whose interval is entirely above 0 (beats hold) in the cross-validated scheme (6 per series: 3 leads x 2 years):

| Series | hurdle expected | hurdle hard | ridge | peak-weighted ridge | trend |
|---|---|---|---|---|---|
| Tarbela | 6 | 3 | 6 | 6 | 0 |
| Warsak | 2 | 2 | 2 | 2 | 0 |
| Mangla | 0 (2 worse) | 0 (2 worse, tiny) | 0 (3 worse) | 0 (3 worse) | 1 |

## What we found

- **The hurdle model does not predict the release better than ridge.** On Tarbela it beats "hold" in both years at all three leads (6 of 6), exactly as ridge does; the point scores differ by about 0.05 and neither is clearly ahead (we did not bootstrap hurdle against ridge directly). On Warsak both give small gains in some comparisons only. On Mangla nothing beats "hold".
- **Where it does help is in not doing harm.** At Mangla in 2025 (a flat release) the expected-value hurdle loses -0.33 at lead 2, against -2.24 for ridge and -3.18 for peak-weighted ridge. The hard rule loses nothing (0.00) because it never moves. This is a better failure mode, not a win: the best it can do at Mangla is match "hold".
- **The move itself is barely predictable.** The AUC of the stage-1 probability is 0.45 to 0.70 for Tarbela and Warsak and often below 0.5 for Mangla in 2022 (0.29 to 0.44, worse than a coin). It is rarely better than the plain signal "the release changed yesterday" (AUC 0.4 to 0.77). Brier skill over the training base rate is -0.04 to 0.07 on the main threshold. The 0.05 threshold gives more Tarbela signal (Brier skill 0.06 to 0.18) because small moves are common and partly follow the season; at 0.20 there is no signal.
- **The Tarbela gain is probably the season and inflow**, not decision-making: the inflow and level features carry it, and ridge uses them too.
- **Direction is not learned from the data.** The share of up-moves among all moves is 41% to 50% for every dam. A signed size model has little to learn from.

## What this means

E8's conclusion stands: with the inputs we have, the release decision is close to unpredictable at 1 to 3 days. "Hold the last release" is the right default at Mangla and a safe fallback at Warsak; at Tarbela a ridge or hurdle model adds 0.1 to 0.2. The hurdle's practical value is as a **safeguard**: it avoids the large losses that ridge makes at a flat release. Better release prediction needs new information: reservoir operating rules or rule curves, the dam authority's own release schedule, or snow-melt and inflow forecasts (N7 to N9), not a more complex model on these inputs.

## Limits

- 0.10 is a fixed definition of a move. At 0.05 and 0.20 the event rates and signals change (see `change_event_scores.csv`, schemes `cv_threshold_*`), so the "move" result depends on the definition.
- Two test seasons of about 90 monsoon days, 5 measured years in total. A large share of the Mangla 2025 effect is the one flat season (E1, E8).
- Hurdle against ridge was not bootstrapped directly; only each against "hold".
- Intervals on single series with few events are wide.
