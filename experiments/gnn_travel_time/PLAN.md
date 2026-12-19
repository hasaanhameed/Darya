# GNN bet: learned travel-time river graph — plan written before the run (16 Dec 2026)

*Research prototype, not an official flood-warning service.* The question, model, baselines and pass bars below were fixed before any model ran.
The "Implementation details" section was also written and committed before the first training run. Every result is reported, pass or fail.

## Pre-registration (as written)

**Question:** can a directed GNN on the 19-node FFC river network learn each reach's flood travel time, and forecast better than ridge with upstream gauges?

**Data:** `ffc_daily_flows`, 19 nodes, Jul–Oct of 2014–2018 and 2020–2023 (9 seasons). Same features and availability rule as `exp/ffc-benchmark` (a value for day d is known on the morning of d+1). Optional node input: GloFAS at each node, as in benchmark bet 5. Leave-one-season-out, 9 folds.

**Graph:** 19 FFC nodes; directed upstream → downstream edges from the benchmark's river-network config; dams and barrages flagged as node types.

**Model (fixed):** directed message passing; each edge has a learned delay (soft attention over lags 0–5 days) whose weights may depend on upstream flow tercile. 2 layers, hidden 32, dropout 0.2, weight decay, early stopping on an inner validation season. 5 seeds, report mean and spread. No hyperparameter search beyond this.

**Baselines:** persistence; ridge with upstream gauges; ridge with upstream gauges plus GloFAS.

**Score:** pNSE = 1 − SSE(model)/SSE(persistence), per node and lead, leads 1, 2, 3, 5; same rising-limb subset as benchmark bet 2.

**Pass bars:**
- **G1:** GNN median pNSE across 19 nodes beats ridge+upstream by at least +0.05 at lead 2 or 3, 5-seed spread not crossing zero.
- **G2:** on rising days at Guddu, Sukkur, Kotri at lead 2, GNN ≥ ridge+upstream at 2 of 3.
- **G3 (novelty):** learned delays stable across seeds (same peak lag in ≥ 4 of 5 seeds) for at least 4 of 6 main-stem reaches, reported next to published wave speeds; shorter delays at high flow reported as a finding.
- **G4:** report every node and lead including losses; Tarbela and Mangla separately.

A pass on G3 alone counts as a novel finding; fail on all four is reported as a negative result.

## Implementation details (fixed before the first run)

**Graph.** Edges from `river_edges.csv`. Ghazi Barotha and Warsak have no FFC data: Tarbela → Ghazi Barotha → Jinnah becomes Tarbela → Jinnah, and Warsak (no upstream) is dropped. That leaves 18 directed edges over the 19 nodes. Node type comes from `node_types.csv` (dam, barrage, headworks, gauge), one-hot.

**Node state.** Per node and day: log1p inflow and log1p release (outflow where FFC gives it on > 50% of days, else inflow — same rule as the benchmark's `release_column`), each standardised with the training seasons' mean and spread. Missing inputs are forward-filled inside the season and carry a missing flag. Loss is only taken on observed values.

**One-day step.** For a day s, every node v:
1. Own encoder: the node's last 10 days (s−1 … s−10) of both channels and flags, its node type and a learned 4-number node embedding → MLP → hidden 32.
2. Layer 1: h1 = ReLU(own + Σ over upstream edges u→v of W·Σ_d a_uv(d)·φ(x_u(s−d))), d = 0…5, φ a linear embedding of the upstream node's channels.
3. Layer 2: h2 = ReLU(W·h1_v(s) + Σ_u W'·Σ_d a_uv(d)·h1_u(s−d)), the same edge delay a_uv as layer 1.
4. Output: the change in both channels from day s−1 (residual on the last value). Dropout 0.2 after each layer.

**Learned delay.** a_uv(d | k) = softmax over d of learned logits per edge and per upstream flow tercile k (low, middle, high), k taken from the upstream node's release on day s−1 against the training seasons' terciles. 18 × 3 × 6 numbers.

**Forecast.** Issued on the morning of t with data to t−1. The model steps forward one day at a time to t+4 (leads 1–5). Same-day upstream values (d = 0) inside the forecast window are the model's own forecasts: nodes are resolved in upstream-to-downstream order, so no future observation is ever used.

**Training.** Loss = mean squared error of the standardised log values over leads 1–5, both channels, observed targets only. AdamW, learning rate 1e-3, weight decay 1e-4, batch 64 issue days, at most 300 epochs, stop after 30 epochs without improvement on the inner validation season. Inner validation season = the next season after the test season in the season list (wrapping round); the model trains on the other 7. Seeds 0–4.

**GloFAS variant.** A third node channel: GloFAS discharge at the node (log1p, standardised), known only up to t−1 (masked afterwards, as in bet 5's realistic version). 2015–2023 only, so 8 folds. Compared to ridge + upstream + GloFAS on the same seasons.

**Baselines (benchmark code, unchanged).**
- Ridge + upstream, bet-1 configuration: 1 hop of upstream gauges, 7 lags. This is the 19-node reference and is used for **G1**.
- Ridge + upstream, bet-2 configuration: 2 hops, 10 lags. This is the stronger model on the lower barrages and is used for **G2**.
- Ridge + upstream + GloFAS: bet-1 configuration plus GloFAS lags 1–3 (bet 5 realistic), 2015–2023.
- Each comparison is scored on the days where both models have a forecast.

**How the bars are read.**
- G1: per seed, (median over 19 nodes of GNN pNSE) − (median of ridge pNSE). Pass if the mean over seeds is ≥ +0.05 and the smallest seed is > 0, at lead 2 or lead 3.
- G2: rising day = truth > 1.05 × persistence (bet 2). GNN pNSE is the mean over seeds. Pass if ≥ ridge at 2 of Guddu, Sukkur, Kotri.
- G3: per seed, an edge's delay profile is the attention averaged over the 9 folds and the 3 terciles; its peak lag is the argmax. A reach is stable if ≥ 4 of 5 seeds share the same peak lag. Main-stem reaches: Tarbela→Jinnah, Jinnah→Chashma, Chashma→Taunsa, Taunsa→Guddu, Guddu→Sukkur, Sukkur→Kotri. Published delays (`river_edges.csv`): 3, 0.5, 2.5, 4, 1, 3 days. "Shorter at high flow": expected delay Σ d·a(d) in the high tercile vs the low tercile.
- G4: full table of every node and lead, all models.

A 5-seed ensemble (mean forecast) is reported as an extra, not used for any verdict.

**Tools.** Plain PyTorch (19 nodes need no graph library). Experiment code only; nothing here goes into the app.
