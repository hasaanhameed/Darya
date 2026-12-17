# Handover for Ali: experiment V1, virtual river stations

**From:** Rohail, 2026-12-15. **Needed for:** the mid defense on Friday 18 Dec, 10:00.
**Status:** done. The final run on 2022 and 2023 was made on 2026-12-17 and **failed** the pass rule. Results: `apps/backend/experiments/reports/V1/REPORT.md`. The rest of this file is kept as it was before the run.

## The test in one line
Hide the real gauges at Taunsa, Guddu, Sukkur and Kotri, rebuild their flow from the four upper gauges only (Tarbela, Jinnah, Chashma, Mangla), then compare with what the hidden gauges really measured.

## What you need to do
**Day 1**
1. Branch from the latest `main`. The FFC data is already in the dev database (`ffc_daily_flows`), so there is nothing to ingest.
2. Save the script below as `apps/backend/scripts/run_experiment_v1.py`. Use your experiments environment: it needs `scikit-learn` and `matplotlib`, which `main` doesn't list.
3. From `apps/backend`, run `python -m scripts.run_experiment_v1 --pilot` and check you get the pilot table below. It took about a minute here.
4. Commit this file with the pass rule, then run `python -m scripts.run_experiment_v1` **once**. This trains on 2014–2021 and tests on 2022 and 2023.

**Day 2**

5. Write a short `REPORT.md` in `apps/backend/experiments/reports/V1/`: pass, partial or fail, the table, and the chart.
6. Put the Guddu and Sukkur panels of `virtual_stations.png` on a slide.

Outputs are `part1_lower_indus.csv`, `part2_one_station_hidden.csv` and `virtual_stations.png`.

## Pass rule (fixed before the run)
- **Main cells:** Guddu and Sukkur.
- **Pass:** at both stations, SVR beats `chashma_routed` by at least +0.03 NSE in 2022 **and** in 2023, and the interval for both years together (`year = both`) is above 0.
- **Partial:** only one of the two stations passes.
- Report Taunsa and Kotri whatever they show.
- **Don't change settings after seeing 2022 or 2023.** If something needs fixing, test it with `--pilot` and write down the change.

## Background
**What we were asked for.** The mid defense is on Friday. We want **one** experiment that:
- builds on whichever of your methods worked best;
- uses the new FFC data;
- stays on our main theme, virtual stations: estimating values where we have no station, from the stations around it;
- can be finished in two days and shown to the committee.

**What your experiments showed** (from your reports, the build plan and the novel-methods summary)

| Area | Result | What it means for V1 |
|---|---|---|
| Rebuilding a dark river gauge (B1) | Median NSE 0.94 with SVR or MLP | The method V1 reuses |
| River station that never had a gauge (B2) | Nothing beat raw GloFAS, 0.505 | Only 6 stations to learn from; FFC changes that |
| Rebuilding a GloFAS node from its neighbours (B3) | 0.98 with a random forest | Neighbours carry the signal, but this was modelled flow, not measured |
| Virtual rain gauges (X1, X8) | Auto kriging is the best kriging; 20+ models tie | Limited by the gauge network, so little left to gain in two days |
| Sentinel-1 water area (X3) | +0.18 and +0.24 NSE with GloFAS on two braided reaches | Promising, but needs barrage flows to calibrate. FFC now has them, so it is a good follow-up |
| Flow forecasting (R5C) | Kernel ridge beat ridge at Chashma lead 1 and Tarbela outflow leads 3 and 7 | The confirmed forecasting win, but not a virtual station |
| Neural, graph, routing and foundation models | None beat ridge | Not worth trying again this week |

**What is new: the FFC data.** We read the daily flow tables from the Federal Flood Commission's annual flood reports.
- 20,237 rows: 19 of our 21 nodes, against 6 from WAPDA. Warsak and Ghazi Barotha are not in it.
- Nine flood seasons, July to October: 2014–2018 and 2020–2023. Khanki starts in 2018.
- It includes 157 station-days at High flood level or above. Your WAPDA record had 5.
- The highest daily outflows agree with FFC's separately published yearly peaks (median ratio 0.99).
- Details are in `docs/DATA.md` and `docs/handovers/ffc-daily-flows-and-frontend.md`.

**How it fits the papers you suggested**
1. *Virtual rain gauges at the network's ceiling* (your strongest): V1 is the river version of the same question, how far the stations you have can stand in for the ones you don't.
2. *When simple models win on a regulated river*: V1 could add a section with many more measured stations. The FFC data also eases its main limit, 6 measured nodes from 2022.
3. *Probability alerts*: not affected by V1.

V1 alone is not a paper yet. Decide that after the 2022 and 2023 scores.

## Why this one
- **It builds on your best virtual-gauge result for river flow.** B1 rebuilt a dark WAPDA gauge with a median NSE of 0.94 (MLP and SVR). V1 uses the SVR.
- **It fixes what stopped B2.** For places with no gauge, nothing beat raw GloFAS (0.505), with only 6 stations to learn from. The new FFC data has 19 stations and 9 flood seasons (2014–2018, 2020–2023).
- **It covers the gap you named.** Your summary lists Taunsa → Kotri as the reaches Darya can't gauge. We can now check an estimate there against real measurements.
- **It matches real life.** WAPDA's sheets give us the upper gauges daily. FFC's barrage tables come out months later, in the annual report. So we can train on old FFC years and estimate the barrages live.
- **It is easy to show:** one chart with the hidden gauge, our estimate and GloFAS.

We left rain out because your X1 result shows the rain gauges are already near their limit, and PMD data stops in 2015.

## Pilot results
Trained on 2014–2018, tested on 2020 and 2021 together (226 days). NSE: 1 is perfect, below 0 is worse than guessing the average.

| Hidden station | **Virtual station (SVR)** | Chashma only, delayed | GloFAS, corrected | GloFAS, raw | Typical error |
|---|---|---|---|---|---|
| Taunsa | **0.91** | 0.88 | 0.58 | 0.06 | 5% |
| Guddu | **0.84** | 0.74 | 0.47 | −2.01 | 10% |
| Sukkur | **0.79** | 0.59 | 0.49 | −3.87 | 11% |
| Kotri | 0.39 | **0.43** | 0.12 | −13.1 | 31% |

- **Guddu and Sukkur are the real win.** The gain over simple routing is +0.10 (95% interval 0.02 to 0.18) and +0.20 (0.09 to 0.33).
- **Taunsa is good, but simple routing is nearly as good.** The gain is +0.02 and not clear.
- **Kotri does not work.**
- **Peaks come out too low.** On the highest 10% of days the estimate is 18% low at Taunsa, 27% at Guddu and 33% at Sukkur. It caught 43 of 76 Low-flood days at those three, with 1 false one.

With every other year used for training (leave-one-year-out, 2015–2021), the SVR scored 0.89, 0.93, 0.90 and 0.61. Those folds train on later years too, so treat them as an upper bound.

**How exploratory this was:** we compared ridge, SVR and extra trees, and SVR with and without rain, on 2015–2021, and picked SVR. Its settings were set once, not tuned. That is why 2022 and 2023 must stay a clean final test.

## Part 2: one station hidden, a gauge on both sides
The same script also runs plain interpolation. It pretends a station never existed and averages its upstream and downstream neighbours, with no training. This shows **where** virtual stations can be trusted.

| Pilot, 2020–2021 | Interpolated | Copy upstream | Raw GloFAS |
|---|---|---|---|
| Jinnah | 0.91 | 0.91 | −0.03 |
| Chashma | 0.94 | 0.92 | 0.19 |
| Taunsa | 0.90 | 0.95 | 0.04 |
| Guddu | 0.94 | 0.86 | −2.06 |
| Sukkur | 0.68 | 0.97 | −4.17 |
| Khanki | 0.82 | 0.70 | 0.41 |
| Trimmu | 0.64 | 0.37 | −0.15 |
| Qadirabad | 0.35 | 0.48 | 0.43 |
| Rasul | 0.29 | 0.68 | −0.42 |
| Sidhnai, Islam, Panjnad | below 0 | −2.14 to 0.39 | below −4 |

It works on the main Indus and fails at several Punjab barrages, probably because canals take or add much of the water there. Copying the upstream gauge is sometimes just as good, so don't claim that interpolation always wins. Part 2 has no pass rule; it is a supporting map.

## Data traps
The script already handles the first three.
- **FFC dates run one day late** against WAPDA at Tarbela, Chashma and Mangla, so every FFC date is shifted back a day. For the other barrages this is an assumption.
- **Bad values:** rows flagged `suspect_…` or `copied_…` for a flow column are left out of that column. Some could be real flood days, so check any that fall in the 2022 peak.
- **The first 10 days of each season are not scored in Part 1,** because the model needs 10 days of history.
- **Live use is not tested.** FFC's Tarbela, Chashma and Mangla inflows repeat WAPDA's, but Jinnah differs by about 5%, and Chashma's outflow by about 6%.

## What could go wrong
- **2022 is a hard year.** Much of that flood came from rain and hill torrents that join below Chashma, which the upper gauges cannot see. Guddu, Sukkur and Kotri may come out too low.
- **If it fails, it is still worth showing.** It would tell us the upper gauges alone are not enough in a local-rain flood, and that Taunsa or Guddu needs a live feed.

## What to tell the committee
Fill in the numbers after the run:

> "We hid four real barrage gauges and rebuilt their flow from gauges hundreds of kilometres upstream. At Guddu and Sukkur our virtual station scored __ and __, against __ and __ for the global model GloFAS. We fixed the pass rule before looking at the test years."

**Say:** it estimates **today's** flow, it needs past records from the station, and it underestimates peaks.
**Don't say:** that it is a forecast, that it works for a place that never had a gauge (only Part 2 tests that), or that it is a flood warning.

**Likely questions**
- *Why not just use GloFAS?* It doesn't take out canal withdrawals, so it runs far too high downstream.
- *Isn't this just copying the upstream gauge?* That is the `chashma_routed` baseline, and the pass rule requires beating it.
- *Why not a neural network?* In B1, SVR and MLP tied (0.943 and 0.944). SVR is simpler and gives the same answer every run.

## Script
Save as `apps/backend/scripts/run_experiment_v1.py`. It only reads from the database.

```python
"""V1: virtual river stations (docs/handovers/virtual-river-stations.md). From apps/backend: python -m scripts.run_experiment_v1 [--pilot]"""
import asyncio
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from sqlalchemy import text

from app.core.database import engine

PILOT = "--pilot" in sys.argv
LAST_TRAIN_YEAR, TEST_YEARS = (2018, [2020, 2021]) if PILOT else (2021, [2022, 2023])
OUT = Path("experiments/reports/V1_pilot" if PILOT else "experiments/reports/V1")
LIVE = ["tarbela", "jinnah", "chashma", "mangla"]      # the only gauges Part 1 may see
HIDDEN = ["taunsa", "guddu", "sukkur", "kotri"]
LAGS = range(11)                                       # today and the 10 days before
LOW_CFS = {"taunsa": 250_000, "guddu": 200_000, "sukkur": 200_000, "kotri": 200_000}
UPSTREAM = {"jinnah": ["tarbela", "nowshera"], "chashma": ["jinnah"], "taunsa": ["chashma"],
            "guddu": ["taunsa", "panjnad"], "sukkur": ["guddu"], "khanki": ["marala"], "qadirabad": ["khanki"],
            "rasul": ["mangla"], "trimmu": ["rasul", "qadirabad"], "sidhnai": ["balloki"], "islam": ["sulemanki"],
            "panjnad": ["trimmu", "sidhnai", "islam"]}  # Part 2: stations with a gauge on both sides
DOWNSTREAM = {up: node for node, ups in UPSTREAM.items() for up in ups} | {"sukkur": "kotri"}


async def read(query):
    async with engine.connect() as connection:
        result = await connection.execute(text(query))
        return pd.DataFrame(result.fetchall(), columns=list(result.keys()))


async def load():
    last = max(TEST_YEARS)
    ffc = await read(f"select node_id, observed_on, inflow_cfs, outflow_cfs, flags from ffc_daily_flows "
                     f"where extract(year from observed_on) <= {last}")
    glofas = await read("select node_id, observed_on, discharge_m3s from glofas_discharge "
                        f"where observed_on between '2015-01-01' and '{last}-12-31'")
    await engine.dispose()
    return ffc, glofas


def wide_flow(ffc, column, days):
    bad = ffc["flags"].map(lambda flags: any(f in (f"suspect_{column}", f"copied_{column}") for f in flags or []))
    values = ffc[column].astype(float).where(~bad)
    return ffc.assign(value=values).pivot(index="day", columns="node_id", values="value").reindex(days)


def log(flow):
    return np.log(flow.clip(lower=500))


def nse(obs, pred):
    return 1 - np.sum((obs - pred) ** 2) / np.sum((obs - obs.mean()) ** 2)


def gain_interval(obs, model, baseline, block=10, resamples=1000):
    """95% block-bootstrap interval for NSE(model) - NSE(baseline)."""
    rng = np.random.default_rng(0)
    gains = []
    for _ in range(resamples):
        starts = rng.integers(0, len(obs) - block + 1, int(np.ceil(len(obs) / block)))
        rows = (starts[:, None] + np.arange(block)).ravel()[:len(obs)]
        gains.append(nse(obs[rows], model[rows]) - nse(obs[rows], baseline[rows]))
    return np.percentile(gains, [2.5, 97.5])


def part1(inflow, outflow, glofas, days):
    """Rebuild the lower Indus from the four upper gauges."""
    season = pd.DataFrame({"sin": np.sin(2 * np.pi * days.day_of_year / 365.25),
                           "cos": np.cos(2 * np.pi * days.day_of_year / 365.25)}, index=days)
    lags = pd.DataFrame({f"{n}_{k}": log(outflow[n].ffill(limit=2)).shift(k) for n in LIVE for k in LAGS})
    x = lags.join(season)
    rows, series = [], {}
    for node in HIDDEN:
        y, g = log(inflow[node]), log(glofas[node])
        usable = x.notna().all(axis=1) & y.notna() & g.notna()
        train, test = usable & (days.year <= LAST_TRAIN_YEAR), usable & days.year.isin(TEST_YEARS)
        svr = make_pipeline(StandardScaler(), SVR(C=1.0, epsilon=0.05, gamma=0.003)).fit(x[train], y[train])
        g_x = season.assign(glofas=g)
        glofas_fit = make_pipeline(StandardScaler(), Ridge(1.0)).fit(g_x[train], y[train])
        # Simple routing: Chashma alone, with the delay that fits the training years best
        fits = {k: Ridge(1e-6).fit(x.loc[train, [f"chashma_{k}"]], y[train]) for k in LAGS}
        delay = min(LAGS, key=lambda k: ((fits[k].predict(x.loc[train, [f"chashma_{k}"]]) - y[train]) ** 2).mean())
        table = pd.DataFrame({
            "observed": inflow.loc[test, node], "virtual_station": np.exp(svr.predict(x[test])),
            "chashma_routed": np.exp(fits[delay].predict(x.loc[test, [f"chashma_{delay}"]])),
            "glofas_fitted": np.exp(glofas_fit.predict(g_x[test])), "glofas_raw": glofas.loc[test, node]})
        series[node] = table
        for year in [*TEST_YEARS, "both"]:
            part = table if year == "both" else table[table.index.year == year]
            obs, model = part["observed"].to_numpy(), part["virtual_station"].to_numpy()
            low, high = gain_interval(obs, model, part["chashma_routed"].to_numpy())
            flood, alarm = obs >= LOW_CFS[node], model >= LOW_CFS[node]
            rows.append({"node": node, "year": year, "days": len(part), "delay_days": delay,
                         **{f"nse_{c}": nse(obs, part[c].to_numpy()) for c in table.columns[1:]},
                         "gain_vs_routed": nse(obs, model) - nse(obs, part["chashma_routed"].to_numpy()),
                         "ci_low": low, "ci_high": high, "median_error_pct": 100 * np.median(abs(model - obs) / obs),
                         "top10pct_bias_pct": 100 * (model[obs >= np.quantile(obs, .9)].sum()
                                                     / obs[obs >= np.quantile(obs, .9)].sum() - 1),
                         "flood_days": flood.sum(), "flood_days_caught": (flood & alarm).sum(),
                         "false_flood_days": (~flood & alarm).sum()})
    return pd.DataFrame(rows), series


def part2(inflow, outflow, glofas, days):
    """Hide one station as if it never existed; average its upstream and downstream neighbours."""
    rows = []
    for node, ups in UPSTREAM.items():
        table = pd.DataFrame({"observed": inflow[node], "upstream": outflow[ups].sum(axis=1, min_count=len(ups)).shift(1),
                              "downstream": inflow[DOWNSTREAM[node]], "glofas_raw": glofas[node]})
        table["interpolated"] = np.exp((log(table["upstream"]) + log(table["downstream"])) / 2)
        table = table[days.year.isin(TEST_YEARS)].dropna()
        rows.append({"node": node, "days": len(table), **{f"nse_{c}": nse(table["observed"], table[c])
                     for c in ["interpolated", "upstream", "downstream", "glofas_raw"]}})
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ffc, glofas = asyncio.run(load())
    ffc["day"] = pd.to_datetime(ffc["observed_on"]) - pd.Timedelta(days=1)   # FFC prints the next day's date
    days = pd.date_range("2014-06-30", f"{max(TEST_YEARS)}-10-30")
    inflow, outflow = wide_flow(ffc, "inflow_cfs", days), wide_flow(ffc, "outflow_cfs", days)
    outflow["nowshera"] = inflow["nowshera"]                                 # a river gauge with one value
    glofas["day"] = pd.to_datetime(glofas["observed_on"])
    glofas = glofas.pivot_table(index="day", columns="node_id", values="discharge_m3s", aggfunc="first")
    glofas = glofas.astype(float).reindex(days) * 35.3147                    # m3/s to cusecs

    lower_indus, series = part1(inflow, outflow, glofas, days)
    neighbours = part2(inflow, outflow, glofas, days)
    lower_indus.to_csv(OUT / "part1_lower_indus.csv", index=False)
    neighbours.to_csv(OUT / "part2_one_station_hidden.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(lower_indus.round(2).T, neighbours.round(2), sep="\n\n")

    fig, axes = plt.subplots(len(HIDDEN), len(TEST_YEARS), figsize=(13, 12), squeeze=False)
    for row, node in zip(axes, HIDDEN):
        for ax, year in zip(row, TEST_YEARS):
            part = series[node][series[node].index.year == year] / 1000
            ax.plot(part["observed"], color="black", lw=2, label="Real gauge (hidden from the model)")
            ax.plot(part["virtual_station"], color="tab:blue", lw=2, label="Darya virtual station")
            ax.plot(part["glofas_raw"], color="tab:orange", lw=1, ls="--", label="GloFAS")
            ax.axhline(LOW_CFS[node] / 1000, color="grey", lw=0.8, ls=":", label="FFD Low flood limit")
            ax.set_title(f"{node.title()}, {year}")
            ax.set_ylabel("Inflow (thousand cusecs)")
            ax.tick_params(axis="x", rotation=30)
    axes[0][0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "virtual_stations.png", dpi=150)


if __name__ == "__main__":
    main()
```
