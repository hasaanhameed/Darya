# Darya experimentation plan

**For:** Claude Code, working in the Darya repository.
**Written:** 5 December 2026, from the Darya literature review (`Darya_Literature_Review.docx`, same folder).
**Goal:** first beat Darya's current forecasting baselines honestly, then build and test a novel architecture for the Indus network that can be published.

Read this whole file before starting. Then do the experiments **one at a time, in the order given**. Stop at every point marked **DECISION** and ask the developer.

---

## 0. Rules for running these experiments

These sit on top of the repository's `CLAUDE.md`. If anything here conflicts with `CLAUDE.md`, `CLAUDE.md` wins.

1. **One experiment at a time.** Finish an experiment, write its report (section 3), add a dated line to `docs/PROGRESS.md`, and stop. Summarise the result for the developer in plain words and wait for a go-ahead before starting the next one.
2. **Ask at every DECISION.** Explain the options simply, give their trade-offs and your recommendation, and let the developer choose. Record the choice as an ADR in `docs/DECISIONS.md`. Do not add a framework, library or service without an ADR.
3. **Never commit or push without explicit permission.** When allowed, use Conventional Commits, one logical change per commit (for example `feat: add persistence and upstream-lag baselines`, `test: add leakage checks for as-of dataset`).
4. **Never modify raw files under `data/`.** Write derived datasets to a separate derived folder (see E0) and results to the results folder chosen at DECISION D3.
5. **Never leak future data.** Every input to a forecast issued at time t₀ must have been available at t₀ (section 2.2). Write tests that fail if this is broken.
6. **Units.** Store and report flows in cusecs (`*_cfs`), levels in feet (`*_ft`), storage in MAF. Convert only at the model boundary (input scaling and inverse scaling), in one clearly named function.
7. **WAPDA data:** parse only the per-day sheets. Never use the "Summary"/"Monthly" sheets (see `docs/DATA.md`).
8. **No official-warning wording** in any figure, report or UI text. Darya is a support tool.
9. **Write obvious code.** Only what each experiment needs; no speculative options or abstractions. Each module has one job: data, models, training, evaluation, reporting.
10. **Reproducibility.** Fix and log random seeds. Log the git commit, config, data version (hash of the derived dataset) and run time for every run.

---

## 1. Decisions to settle before E0

Ask the developer about these together at the start, with your recommendation. Record each as an ADR.

- **DECISION D1. Deep-learning stack.** `CLAUDE.md` lists PyTorch + PyTorch Geometric as planned but not decided.
  - *Recommendation:* PyTorch plus PyTorch Geometric. Most of the graph-forecasting literature and code uses them, and they run on CPU for a graph this small.
  - *Alternative:* plain PyTorch with hand-written message passing. It has fewer dependencies, and the graph has only about 24 nodes.
- **DECISION D2. Experiment-tracking platform.** This is where the developer reads results.
  - *Recommendation:* **MLflow**, run locally. It is free and needs no account. It gives a web UI (`mlflow ui`) where runs can be compared side by side, sorted by metric, and their plots and reports opened.
  - *Alternative 1:* Weights & Biases. Its dashboards are nicer, but it needs an account and uploads results to their cloud.
  - *Alternative 2:* no tracker, only CSV files plus the generated reports. This is the simplest option, but comparing runs is harder.
  - Whatever is chosen, every experiment also produces a plain `REPORT.md` with figures (section 3), so results can be read without the tracker.
- **DECISION D3. Where research code and results live.** Propose a conventional layout and let the developer choose. For example:
  - reusable code (dataset building, models, metrics) inside the backend package, under a `forecasting/` module, because the API will serve the chosen model later;
  - experiment configs in `experiments/configs/`;
  - generated reports in `experiments/reports/<experiment-id>/` (committed);
  - raw run outputs and checkpoints in a git-ignored folder.
- **DECISION D4. Forecast issue time.** *Recommendation:* 08:00 PKT daily, the time WAPDA and FFD bulletins report. Flows for day d are then known on day d, and leads are d+1, d+2 and d+3.
- **DECISION D5. Forecast target per node.** *Recommendation:* daily flow in cusecs. Use **outflow** at barrages and dams, because PMD-FFD flood categories are defined on outflow. Use observed discharge at plain gauges. Stage or level stays secondary, because the category thresholds are in discharge.
- **DECISION D6. Training period and test years.** Confirm the earliest usable year in the WAPDA archive.
  - *Default:* train and validate on all years up to and including 2021. **2022 and 2025 are test seasons only.**
  - Also run an "operational update" setting in which the 2025 model is retrained on all data up to the end of 2024, 2022 included.
  - If 2023–2024 data exist, they are used only in that setting.

---

## 2. Common protocol (applies to every experiment)

### 2.1 Splits

- **Frozen test:** train on years ≤ 2021 (training block), then score 2022 and 2025 without retraining.
- **Model selection:** use blocked, leave-one-monsoon-out cross-validation inside the training years, with a gap at least as long as the input window between training and validation blocks. Never tune on 2022 or 2025.
- **Operational update (secondary):** retrain on all years ≤ 2024 and score 2025.
- **Report 2022 and 2025 separately**, never pooled. They are different regimes:
  - 2022 was a Kabul/Indus flood with heavy Sindh rainfall and large unobserved lateral inflow.
  - 2025 was an eastern-rivers flood driven by releases from India. It set a record at Qadirabad (literature review, chapter on Pakistan and the Indus).
- **Flood-season focus:** compute every metric on the full year and on the monsoon season (1 July – 30 September) separately. Headline the monsoon season.

### 2.2 As-of data rule (no leakage)

Build a **data-availability table**: for each node and variable, record when a value becomes known (for example, the WAPDA value for day d at 08:00 PKT on day d; IMERG Early about 4 h after the observation; IMERG Late about 12–14 h; IMERG Final about 3.5 months, so never usable in real time).

The dataset builder must use this table to construct every input window as of the issue time. Add tests that:

- deliberately shift a target by one day and confirm the harness catches it;
- confirm that no test-season value appears in any training-time normalisation statistic.

Rainfall over the forecast window is allowed only in three labelled tiers (E4):

- (i) none;
- (ii) real archived forecasts;
- (iii) observed future rainfall, labelled as a **perfect-forecast upper bound** and never used as the headline.

### 2.3 Nodes and graph

Use the repository's node list (about two dozen dam, barrage and gauge nodes). The directed graph runs upstream → downstream.

For each edge, store a prior **travel time** in days. Start from the published routing times, then check them against cross-correlation of the training data:

- Tarbela → Kalabagh about 3 d, → Chashma about 3.5 d, → Taunsa about 6 d, → Guddu 9–11 d, → Sukkur 10–12 d, → Kotri 13–15 d;
- Tarbela → Taunsa measured at about 90 h in 2010.

Tag each node by type:

- **headwater/boundary:** for example Tarbela inflow, Nowshera, Mangla inflow, Marala, Jassar, Ganda Singh Wala;
- **dam**;
- **barrage**;
- **downstream main-stem.**

Results are always reported by node type, because the literature shows that gains from graphs, rainfall and transfer differ by node type.

### 2.4 Flood categories

Load the FFC per-station discharge thresholds (Low, Medium, High, Very High, Exceptional; they apply to outflow) into a versioned reference table, with the source and the date retrieved. The literature review lists them for every Darya node from the FFC classification page. Sites without published thresholds get no categorical scores.

### 2.5 Metrics (one shared evaluation module)

Compute every metric per node, per lead (1, 2, 3 days), per test season, and pooled by node type.

**Deterministic**
- **Persistence-NSE** = 1 − SSE(model) / SSE(persistence). This is the headline score: raw NSE will be about 0.95–0.99 at these leads and says almost nothing.
- RMSE and MAE in cusecs.
- NSE and KGE (with r, α, β), for comparison with other papers. Read KGE against −0.41, not 0.
- Peak magnitude error (%) and peak timing error (days, within ±2 days) per flood event.
- FHV: bias in the top 2% of flows.

**Categorical (per FFC category k ≥ Medium)**
- POD (hit rate), FAR, CSI and frequency bias, shown on a performance diagram.
- Events are matched within ±1 day.
- A confusion matrix over categories, including the share of forecasts that are two or more categories off.
- The count n behind each cell. Give intervals when n is small.

**Probabilistic (from E6 on)**
- CRPS and CRPS skill against persistence.
- PIT histogram and reliability diagram.
- Coverage and width of the 80% and 95% intervals. Headline the **coverage at and above the High category**, not overall coverage.
- Brier score for P(category ≥ k), and the ranked probability score over the five categories.

**Significance**
- Diebold–Mariano test on daily loss differences per node and lead, with Holm correction across nodes.
- Block bootstrap (10–15-day blocks, or whole flood events) for event scores, with 95% intervals.
- Call a model better only when the interval excludes zero in **both** 2022 and 2025. Otherwise say "no clear difference".

**Seeds:** neural models are trained with 5 seeds. Report the mean and the spread.

### 2.6 Leaderboard

Keep one cumulative table, `experiments/reports/LEADERBOARD.md`, regenerated after each experiment. Rows are models; columns are persistence-NSE at leads 1, 2 and 3, the event CSI at High+, and the peak timing error, each for 2022 and 2025, split by node type.

---

## 3. What every experiment must produce (so results are easy to understand)

Each experiment writes `experiments/reports/<id>/REPORT.md`, plus figures as PNG files, and logs every run to the tracker (D2). The report has, in this order:

1. **One-paragraph answer** in plain words. What was asked, what was found, and how sure we are (for example "Graph edges improved 3-day forecasts at Guddu, Sukkur and Kotri by 0.08 persistence-NSE in both 2022 and 2025; no clear difference at headwater nodes.").
2. **Setup:** data version, configs, seeds, compute time.
3. **Standard figures:**
   - Skill-vs-lead plot per node type (persistence-NSE, with persistence at 0).
   - Heatmap of nodes × leads, coloured by the change in persistence-NSE versus the reference model.
   - 2022 and 2025 hydrographs at 4 key nodes (one headwater, one dam, one barrage, Kotri), with observations, the model and persistence, and FFC thresholds drawn as horizontal lines.
   - Performance diagram (POD vs success ratio, with CSI contours) for High+.
   - For ablations, a bar chart of the change versus the reference, with bootstrap intervals.
4. **Tables:** the main metrics per node type and season, plus a link to the full per-node CSV.
5. **What this means for the next experiment**, and any surprise or data problem found.

Keep plots simple: labelled axes with units, one message per figure.

---

## 4. The experiments

Order and purpose at a glance:

| ID | Experiment | Why | Paper it feeds |
|---|---|---|---|
| E0 | Data audit and as-of dataset | Everything rests on it | Dataset paper |
| E1 | Strong simple baselines + evaluation harness | The bar every model must beat | All |
| E2 | Non-graph neural baselines (LSTM) | Separates "upstream info" from "graph learning" | P1 |
| E3 | Graph ablation: when does topology help? | Cheapest publishable result | **P1** |
| E4 | Rainfall inputs and leakage tiers | Where rain matters in a regulated network | P1 / P4 |
| E5 | Gauge-outage robustness | Real floods knock out gauges | **P2** |
| E6 | Probabilistic forecasts and conformal coverage | Uncertainty range for the risk layer | **P3** |
| E7 | State updating (data assimilation) ladder | Makes Darya a real digital twin | P4 |
| E8 | Flagship: regulation-aware routing graph | The novel architecture | **P5 (main)** |
| E9 | Extreme-aware training and extrapolation test | 2022/2025 exceed the training range | P5 |
| E10 | Transfer and foundation models (optional) | Short-record problem | P6 |
| E11 | External benchmark vs GloFAS (optional) | Shows skill against an operational system | P6 |
| EO-1 | Satellite water-extent baseline (parallel track) | Feeds the twin and later papers | P7 |

---

### E0. Data audit and as-of dataset

**Goal.** Build one clean, versioned, leakage-safe daily dataset for every node, and find out what is actually in the data.

**Steps.**
1. From the per-day WAPDA sheets (and other ingested sources documented in `docs/DATA.md`), build a long table: `date`, `node_id`, `variable`, `value`, `unit`, `source`, `observed_at`, `ingested_at`, `quality_flag`. Variables are inflow (cfs), outflow (cfs), level (ft) and storage (MAF) where available.
2. Write a **data card** (`experiments/reports/E0/REPORT.md`) covering:
   - years covered and missing days per node, as a gap heatmap of nodes × years;
   - each year's peak per node compared with FFC historic peaks;
   - days where the reading exceeds design capacity (flag them as uncertain);
   - suspected rating-curve or unit errors;
   - barrage withdrawal estimated as inflow minus outflow, and its seasonal pattern.
3. Build the node graph with node types and prior travel times (2.3). Check each travel time against the cross-correlation lag between neighbouring nodes in the training years, and report both.
4. Build the data-availability table (2.2) and the FFC threshold table (2.4).
5. Write the as-of window builder plus its leakage tests.
6. Freeze the derived dataset and record its hash. All later experiments read only this.

**DECISION:** how to handle gaps.
- *Recommendation:* no heavy imputation. Mask missing values in the loss, and give models a "missing" flag.
- Short gaps of 1–2 days may be linearly interpolated **for inputs only**, never for targets.

**Done when:** the data card exists, the leakage tests pass, and the developer has read the data card.

---

### E1. Strong simple baselines and the evaluation harness

**Goal.** Build the bar. On a slow, dam-buffered river at 1–3 day leads, simple methods are hard to beat. Google's operational study found a linear model on upstream gauges almost as good as its LSTM, at a persistence-NSE of 0.60 versus 0.67 ([Nevo 2022](https://doi.org/10.5194/hess-26-4013-2022)). A no-graph model has also matched graph models on a large European network ([Kirschstein 2024](https://arxiv.org/abs/2405.19836)).

**First:** list and re-run Darya's **current** baselines through the new harness, so that "improve the current baselines" is measured on the same footing.

**Models** (each fit per node and per lead, training years only):
1. **Persistence:** Q(t₀+h) = Q(t₀).
2. **Persistence plus trend:** the last daily change carried forward, with damping.
3. **Day-of-year climatology:** the multi-year mean flow for that calendar day.
4. **Upstream-lag ridge regression:** the node's own last 3 days plus upstream nodes at lags around the travel time (± 1 day), plus day-of-year as sin/cos. This is the main baseline.
5. **Chained linear Muskingum** along the main stem (Tarbela → Kotri) and each tributary, with K and X calibrated on training years. It is a physics reference.
6. **Gradient-boosted trees** (for example LightGBM) on the same lag features as model 4. **DECISION** if this adds a new library.

**Outputs:** the evaluation module (2.5), the first leaderboard, and the E1 report.

**Expected:** persistence and ridge will be strong at main-stem nodes. Write down where each baseline fails (likely headwaters, tributary inflows, and 2025's eastern rivers).

---

### E2. Non-graph neural baselines

**Goal.** Measure how much a neural sequence model adds over E1 **without** any graph. This control makes the E3 result clean.

**Models:**
- (a) Shared LSTM over all nodes, with per-node static features (node type, upstream area if known, design capacity, FFC thresholds), the node's own history, and **upstream node histories concatenated as plain inputs**. The output is a direct multi-horizon head (leads 1–3 together).
- (b) The same model without upstream inputs (own history only).
- (c) Autoregressive inputs on and off. Following [Nearing 2022](https://doi.org/10.5194/hess-26-5493-2022), train with about 50% of past observations randomly hidden, plus an observed/missing flag, so the model still works when gauges are missing.

**Settings:**
- Input window: 30 days by default; also try 60 days.
- Targets: log1p(cusecs), scaled per node by that node's "High" threshold or its training-period 99th percentile. **DECISION** which scaling.
- Loss: masked MSE on the scaled target.

**Ablation:** direct multi-horizon head vs recursive one-step forecasting.

**Done when:** the leaderboard shows the LSTM variants against E1, per node type.

---

### E3. Graph ablation: when does river topology help? (Paper P1)

**Hypothesis.** On a natural European network, topology added almost nothing ([Kirschstein 2024](https://arxiv.org/abs/2405.19836)). In a **regulated** network, information really does travel along the river through operators' releases. So topology should help at downstream barrages, at longer leads, and when a node's own history is missing. It should not help at headwaters.

**Model.** One fixed architecture:
1. the E2 LSTM encoder per node;
2. directed message passing (1–4 hops) along edges, with each edge carrying its travel-time lag;
3. the forecast head.

Only the graph changes between arms.

**Arms (graph):**
1. No edges (isolated nodes). This equals the E2 model without upstream inputs.
2. Directed one-hop river adjacency.
3. Reachability: each node linked to all upstream nodes, weighted by travel time ([Wang 2025](https://doi.org/10.1038/s44304-025-00083-6) found this "dense" form worked best).
4. Reversed edges (a negative control).
5. Randomly rewired edges with the same degree (a negative control, 5 random graphs).
6. Learned adjacency (Graph WaveNet-style).

**Crossed with:**
- (A) upstream dam and barrage outflows given as known inputs up to t₀, vs (B) not given;
- message-passing depth of 1, 2, 3 and 4 hops (one study found 3 hops best and 4 worse).

**Seeds:** 5. Compare each arm with E2(a) (upstream concatenated, no graph) **and** with the E1 ridge.

**Report:**
- change in persistence-NSE per node, split by node type and by distance from the nearest dam;
- event CSI at High+;
- paired Wilcoxon tests across nodes, plus the significance protocol in 2.5.

A clean "topology does not help, here is where and why" is also a publishable result.

**Paper P1 (workshop):** "When does river topology help flood forecasting in a regulated network? Evidence from the Indus."

---

### E4. Rainfall inputs and leakage tiers

**Goal.** Find where in a regulated network rainfall stops mattering. Do it without leakage.

**Inputs per node:** rainfall averaged over the **incremental** catchment (the land between this node and its upstream nodes) vs the **total** upstream catchment. Products:
- IMERG Early (the only one available on the same day);
- IMERG Late;
- PMD-FFD gauge totals.

Feed each product as a separate channel with a missing-data mask; do not merge them first. For the Upper Indus, Kabul and Jhelum headwaters, add temperature and snowfall (for example ERA5-Land), as training-time covariates only if they are not available in real time. **DECISION** on that last point.

**Tiers** (2.2):
- (i) no future rain;
- (ii) real archived forecasts for days t+1 to t+3;
- (iii) observed future rain, labelled as the upper bound.

**DECISION:** which forecast archive.
- Options: GFS or TIGGE archives for 2022; ECMWF open data, AIFS or GraphCast for 2025.
- Download cost and licence differ.
- If none is affordable, run tiers (i) and (iii) only and say so.

**Arms:** the best E3 model with rain off, IMERG Early, plus gauges, and plus all products; incremental vs total averaging; each tier.

**Report:** the gain from rainfall by node type and by travel time from the nearest upstream gauge or dam.

---

### E5. Gauge-outage robustness (Paper P2)

**Goal.** Real floods knock out gauges: Nowshera went missing at the peak in 2010, and in 2022 inflows from the Sindh drains went unrecorded. Test whether a graph model can keep forecasting when whole nodes go dark.

**Method:**
- During training, randomly drop whole nodes' histories, and separately whole rainfall products.
- Represent each node's input as a masked mean over the sources that are available, extended so a missing node is inferred from its neighbours' messages. This extends [Gauch 2025](https://doi.org/10.5194/hess-29-6221-2025), which handled missing rainfall products, not missing gauges.
- Compare with "fill the gaps first, then forecast".

**Test:** on 2022 and 2025, simulate outages of 1, 3 and 6 nodes:
- chosen at random;
- chosen as the most informative upstream nodes;
- with IMERG or PMD rainfall removed.

**Report:** skill-degradation curves of persistence-NSE and CSI against the number of nodes lost, for each method.

**Paper P2 (workshop):** forecasting through gauge outages during floods.

---

### E6. Probabilistic forecasts and conformal coverage (Paper P3)

**Goal.** Give the risk layer an honest uncertainty range, and test whether it holds during record floods.

**Steps.**
1. Add a probabilistic output to the best model so far: a CMAL head (mixture of 3 asymmetric Laplace distributions). It was the best-calibrated option in [Klotz 2022](https://doi.org/10.5194/hess-26-1673-2022).
2. Wrap its quantiles with **adaptive conformal inference** (ACI, or AgACI so the step size need not be tuned), updated daily per node and lead as observations arrive ([Gibbs 2021](https://arxiv.org/abs/2106.00170), [Zaffran 2022](https://arxiv.org/abs/2202.07282)).
3. Baselines:
   - MC dropout;
   - a 5-member deep ensemble;
   - quantile regression with conformalised quantile regression;
   - split conformal with a frozen calibration set (2020–2021 monsoons). [Auer 2024](https://doi.org/10.5194/hess-28-4099-2024) found this last setup loses coverage.
4. Turn the forecast into P(category ≥ k) per node and lead. Score with the Brier score, ranked probability score and reliability diagrams.

**Headline:** coverage of the 80% and 95% intervals **at and above High**, in 2022 and 2025 separately.

**Paper P3:** conformal flood intervals on a river graph during record floods.

---

### E7. State-updating ladder (data assimilation)

**Goal.** Show that Darya behaves as a digital twin: its state is corrected by new observations, and the gain is measured.

**Ladder** (each step reported at leads 1, 2 and 3):
1. Open loop: no recent observations of the target node.
2. Autoregressive: latest observations used as inputs with a missing flag (from E2(c)).
3. Hidden-state update: adjust the model's internal state to fit the last few days' observations before forecasting.
4. Graph residual propagation: pass the latest forecast errors down the river graph to correct downstream forecasts.

**Also run** an "open-loop twin" alongside the main model at all times, so the assimilation gain is a number Darya can report continuously.

**Expected:** about 10–20% day-1 gain that shrinks by day 3. The new result is **how fast** the gain fades down the Indus cascade, and whether graph propagation slows that fade.

---

### E8. Flagship: regulation-aware routing graph (Paper P5)

**Idea.** Replace generic message passing with **physically structured routing between control structures**, and learn only what physics does not know: the operators.

1. **Edges** are differentiable routing elements. Muskingum–Cunge or lag-and-route, initialised from the travel times in 2.3, with learnable celerity and attenuation. This follows [Bindas 2024](https://doi.org/10.1029/2023WR035337), which did this only for unregulated rivers.
2. **Dam and barrage nodes** are typed control nodes with an explicit mass balance:
   - outflow = inflow − withdrawal − change in storage;
   - storage change is observable at Tarbela and Mangla from level;
   - withdrawal is a learned non-negative sink at barrages, trained against (inflow − outflow) where both are observed.
3. **Operator policy:** a small network predicts release or pass-through from storage, inflow, day of year and season, for forecast leads where the release is not yet known.
4. **Lateral-inflow nodes** are virtual nodes on reaches where water enters between gauges, driven by rainfall over the incremental catchment. Examples: the Kabul–Indus junction, the Sindh right-bank drains and Manchar, and the Indian reaches of the Ravi, Sutlej and Chenab. This targets the failure seen in 2010 and 2022.
5. **Output:** a neural residual on top of the routing prediction, so the model can exceed the training maximum. This matters for 2025.

**Ablations:**
- (i) no operator nodes;
- (ii) operator nodes given the true observed releases (oracle control);
- (iii) learned operator policy;
- (iv) learned policy, but the true release substituted at test time. This separates operator error from routing error.
- Also with and without lateral-inflow nodes, and with and without the residual.

**Compare with:** persistence, the E1 ridge and Muskingum, the best E3 graph model, and E2.

**Extra metrics:**
- network mass-balance closure (cumulative Tarbela → Kotri volume error);
- peak magnitude and timing at Guddu, Sukkur and Kotri;
- a "what-if" test: change one barrage's withdrawal and check that the downstream response is physically plausible. Label all scenarios outside the training range as extrapolation.

**Risk:** withdrawals are partly unobserved, and short records make routing parameters hard to identify. Keep the E3 model as the fallback. If channel data are missing, a simpler mass-conserving graph recurrence with explicit sinks is the backup design.

**Paper P5 (main journal paper):** a regulation-aware differentiable river graph for flood forecasting on the Indus.

---

### E9. Extreme-aware training and extrapolation test

**Goal.** 2022 and 2025 exceed much of the training record. Test whether the models can forecast beyond the training range.

1. **Stress test:** scale upstream inflows to 1.2–3× the training maximum, and plot the predicted downstream peak against the input for each model. A flattening curve is a ceiling. LSTMs are known to saturate ([Baste 2025](https://doi.org/10.5194/hess-29-5871-2025); [Frame 2022](https://doi.org/10.5194/hess-26-3377-2022)).
2. **Frame-style split:** train only on seasons whose peaks stayed below High; test on the rest.
3. **Training changes:** a tail-aware loss (asymmetric-Laplace likelihood or peak-weighted loss), and synthetic large floods created by scaling observed events and routing them through the E8 router. Ablate each, and both together.
4. **Leave-one-flood-out:** rotate which big flood year is held out, to get more than two test events.

---

### E10. Transfer and foundation models (optional; Paper P6)

Compare four routes around the short record:
- (a) zero-shot time-series foundation models (for example Chronos, TimesFM, Moirai);
- (b) the same models fine-tuned with rainfall covariates;
- (c) node models pretrained on large open datasets (Caravan, LamaH-CE), then fine-tuned on Darya;
- (d) Darya-only training.

Report headwater and regulated nodes separately. The literature predicts that transfer helps headwaters and fades at barrages, and measuring that crossover is new. Add a learning curve: train on the last 3, 5 and 8 years, and on all years.

**DECISION:** licences, downloads and compute for each foundation model.

---

### E11. External benchmark against GloFAS (optional; Paper P6)

No published study scores GloFAS or Google Flood Hub at Pakistani barrages. If GloFAS reforecasts for the node locations can be obtained:
- score them with the same harness against Darya's models for 2022 and 2025;
- add event-based categorical skill.

**DECISION:** data access and licence.

---

### EO-1. Satellite water-extent baseline (parallel track; Paper P7)

This can run alongside the forecasting experiments if a team member owns it.

1. **Baseline:**
   - Sentinel-1 VV/VH change detection against a pre-flood seasonal reference;
   - tile-based Otsu thresholding;
   - HAND masking (HAND above 15 m removed);
   - a permanent-water mask.
   - Compare with the Copernicus Global Flood Monitoring product.
2. **Validation:**
   - hand-labelled tiles for 2022 (Dadu/Manchar, the left bank, and the Jacobabad/Larkana/Shikarpur areas used in earlier studies);
   - scores: CSI, F1 and IoU computed over pixels, split by land type (open, cropland, urban, arid);
   - arid false alarms are a known weakness.
3. **Later:** a model that maps forecast flow per reach to flooded area, trained on the Sentinel-1 flood-map history.

---

## 5. Suggested timeline

| When | Experiments | Output |
|---|---|---|
| Weeks 1–2 | E0, E1 | Data card, baselines, leaderboard |
| Weeks 3–4 | E2, E3 | P1 draft (workshop) |
| Weeks 5–6 | E4, E5 | P2 draft (workshop) |
| Weeks 7–8 | E6, E7 | P3 draft; digital-twin metrics |
| Weeks 9–14 | E8, E9 | Main paper P5 |
| Any time | E10, E11, EO-1 | Optional papers |

---

## 6. Kick-off prompt for Claude Code

Paste this into Claude Code from the repository root:

> Read `CLAUDE.md`, then `docs/ARCHITECTURE.md`, `docs/DATA.md`, `docs/DECISIONS.md` and `docs/PROGRESS.md`. Then read `Darya_Experimentation_Plan.md` (it is on my Desktop; I will copy it into `docs/` if you ask). Start with section 1. Explain each decision D1–D6 to me simply, with your recommendation, and wait for my choices. Record each one as an ADR. Then do E0 only, following section 0 and the common protocol in section 2. When E0 is finished, write its report as described in section 3, add a dated line to `docs/PROGRESS.md`, summarise the result for me in plain words, and stop. Do not commit or push without asking me.
