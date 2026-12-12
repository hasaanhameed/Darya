# Round 4 plan: borrow seven years of dynamics from the GloFAS reanalysis (S3)

Written 12 Dec 2026, **before any Round 4 model was run**. Work happens on the `experiments` branch only. Nothing is merged into `main`.

Research prototype. Nothing here is an official flood warning.

## What Round 3 taught us

Both Round 3 experiments (S1 snow and melt features, S2 archived rain forecasts) missed their pre-registered bars. The reports are in `apps/backend/experiments/reports/S1/` and `S2/`. The common lesson is not about snow or rain. **The ridge is starved of data**: gauge flows start in July 2022, so the 2025 forecast learns from about 2.5 years. Extra columns hurt (S1: Tarbela and Chashma got clearly worse), and a 0.2 swing from changing the feature list showed up even with a shuffled forecast (S2). The only things that helped were a calendar signal at 14 days (S1, six day-of-year harmonics, intervals crossing zero in one year) and a small rain-forecast gain at Chashma lead 1 (S2).

So the bottleneck is the short gauge record, not the missing physics. The one long record we already hold is the **GloFAS reanalysis, 1 January 2015 onwards, at the same nodes**. E11 showed GloFAS itself has no skill at 1 to 3 days. That does not mean its *dynamics* are useless as a prior: how flow changes from day to day and through the season is learned from seven extra years (2015 to 2021, all before any gauge year, so no test information).

## S3: a ridge that is pulled toward a GloFAS-trained prior

**Idea.** Fit the same kind of ridge on the GloFAS reanalysis for 2015 to 2021 (inputs and target built exactly like the gauge table: own lags, measured-upstream lags, day-of-year). Its weights become a **prior** for the gauge ridge. The gauge ridge minimises `||delta - b - X w||^2 + alpha ||w - w0||^2` instead of shrinking `w` to zero. With few gauge rows, `w` stays near the GloFAS dynamics; with many, the gauge data take over. This is regularisation toward a prior, a standard idea, but applying it with a global reanalysis as the source for a data-poor gauged system and testing it forward in time is the point of the experiment.

**Prior details.** Built from `discharge_m3s` of the frozen dataset, converted to cfs only at the model input (ADR-034 boundary rule). Dam columns have no GloFAS equivalent and get prior weight 0. The prior's own penalty is chosen on 2021 (fitted on 2015 to 2020), then refitted on 2015 to 2021. Gauge years are never used by the prior.

**Leads.** 1, 2, 3, 7 and 14 (the long leads matter because the prior carries the seasonal shape).

**Variants (all forward in time, test years 2025 and 2026, penalty chosen on earlier supplementary years):**
- `baseline`: the default ridge (same as Rounds 2 and 3).
- `prior`: the full prior (flow dynamics plus day-of-year).
- `prior_calendar_only` (C7): prior built from the day-of-year columns only.
- `prior_dynamics_only` (C8): prior built from the flow columns only.
- `prior_only` (diagnostic): gauge weights fixed at the prior, only the intercept fitted on gauges.
- `calendar` (C2, carried from S1): baseline plus six day-of-year harmonics.

**Hypotheses.**
- H4: `prior` beats `baseline` at leads 3 and 14.
- H5 (mechanism): the gain is larger in 2025 (about 2.5 years of gauge training) than in 2026 (about 3.5 years), because the prior matters more when gauge data are scarcer.

**Headline cells (6).** series `tarbela_inflow`, `jinnah_outflow`, `chashma_outflow` × leads 3 and 14; target days 1 May to 30 September.

**Bar U.** In at least **2 of the 6 headline cells**, `prior` minus `baseline` in persistence-NSE has a 95% block-bootstrap interval entirely above 0 and is at least +0.05, in **both** 2025 and 2026.

**Bar N (novel enough to report), all required:**
1. Bar U.
2. C7: `prior_calendar_only` does not meet the primary bar in 2 or more cells (otherwise the gain is just a seasonal shape).
3. C2: `calendar` does not meet it in 2 or more cells either.
4. In the passing cells, the `prior` gain is larger in 2025 than in 2026 in a majority (H5).
5. `prior` is also not worse than `baseline` with a clear interval at lead 1 to 3 on the other headline series (it must not buy long-lead skill with short-lead damage). Checked as: no series-lead cell in leads 1 to 3, May to September, with an interval entirely below 0 in both years.

## Rules (as Rounds 2 and 3)

Same frozen dataset, folds and forward-in-time protocol. A result counts only if it clears its bar in both 2025 and 2026. Cells are fixed above and are not added or dropped later. Commit pattern as before; never commit data, `.env`, weights or `experiments/runs/`.

## If S3 finds nothing

Round 5 (the last allowed) is designed from what S3 shows, written down with its bars before it runs. The run also stops if a data source needs an account, key, payment or terms.
