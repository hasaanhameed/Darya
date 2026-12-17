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
