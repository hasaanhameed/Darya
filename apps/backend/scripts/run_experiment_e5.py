"""Run E5: gauge-outage robustness (plan E5). Run from apps/backend: python -m scripts.run_experiment_e5

Only Jinnah and Chashma have measured upstream gauges, so only they are scored; a series at a dark node has no
last known value to forecast from. Outage sets are chosen among the measured upstream nodes.
"""

import itertools
import json
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics, reporting
from app.forecast.baselines import Ridge
from app.forecast.evaluation import usable_rows
from app.forecast.folds import train_dates
from app.forecast.outage import FillFirstRidge, NodeDropoutRidge, hide_nodes
from app.forecast.panel import build_views, load_panel
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGET_BY_KEY

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E5.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E5"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E5"
UPSTREAM = {"jinnah_outflow": ["tarbela", "ghazi_barotha", "warsak"],
            "chashma_outflow": ["jinnah", "tarbela", "ghazi_barotha", "warsak"]}
ALPHAS = json.loads((BACKEND_DIR / "experiments" / "runs" / "neural" / "ridge_alphas.json").read_text())


def pnse_monsoon(rows: pd.DataFrame, prediction: np.ndarray, lead: int) -> tuple[float, int]:
    keep = rows.index.month.isin([7, 8, 9]) & rows[f"obs_h{lead}_cfs"].notna().to_numpy()
    obs = rows.loc[keep, f"obs_h{lead}_cfs"].to_numpy()
    return metrics.persistence_nse(obs, prediction[keep], rows.loc[keep, "base_cfs"].to_numpy()), int(keep.sum())


def fit_methods(series: str, lead: int, train: pd.DataFrame) -> dict:
    alpha = ALPHAS[f"{series}|{lead}"]
    return {"plain": Ridge(alpha).fit(train, lead),
            "node_dropout": NodeDropoutRidge(alpha, UPSTREAM[series], CONFIG["outage"]["dropout_copies"],
                                             CONFIG["outage"]["dropout_probability"]).fit(train, lead),
            "fill_first": FillFirstRidge(alpha).fit(train, lead)}


def predict(method: str, model, test: pd.DataFrame, lead: int, dark: list[str]) -> np.ndarray:
    if method == "fill_first" and dark:
        return model.predict_hidden(test, lead, dark)
    if method == "fill_first":
        return model.model.predict_cfs(test, lead)
    return model.predict_cfs(hide_nodes(test, dark) if dark else test, lead)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    views = build_views(load_panel(dataset))
    tables = {s: build_table(views, TARGET_BY_KEY[s], DEFAULT_GROUPS) for s in UPSTREAM}
    rain_tables = {s: build_table(views, TARGET_BY_KEY[s], DEFAULT_GROUPS | {"rain", "glofas"}) for s in UPSTREAM}

    # 1. Which single outage hurts most? Ranked on the supplementary years only, plain ridge.
    ranking = {}
    for series, nodes in UPSTREAM.items():
        loss = dict.fromkeys(nodes, 0.0)
        for year in CONFIG["folds"]["ordering_years"]:
            for lead in (1, 2, 3):
                table = tables[series]
                train = usable_rows(table, lead, train_dates(table.index, [year]))
                test = table[table.index.year == year]
                model = Ridge(ALPHAS[f"{series}|{lead}"]).fit(train, lead)
                base_score, _ = pnse_monsoon(test, model.predict_cfs(test, lead), lead)
                for node in nodes:
                    score, _ = pnse_monsoon(test, model.predict_cfs(hide_nodes(test, [node]), lead), lead)
                    loss[node] += (base_score - score) / 9
        ranking[series] = sorted(nodes, key=lambda n: -loss[n])
    (REPORT_DIR / "informative_order_from_supplementary_years.json").write_text(json.dumps(ranking, indent=2))

    # 2. Outage scenarios on the primary years
    rows = []
    generator = np.random.default_rng(0)
    for series, nodes in UPSTREAM.items():
        scenarios = [("none", 0, 0, [])]
        scenarios += [("single", 1, i, [n]) for i, n in enumerate(nodes)]
        for k in range(2, len(nodes) + 1):
            for draw in range(CONFIG["outage"]["random_draws"]):
                combos = list(itertools.combinations(nodes, k))
                scenarios.append(("random", k, draw, list(combos[generator.integers(len(combos))])))
        for k in range(1, len(nodes) + 1):
            scenarios.append(("most_informative_first", k, 0, ranking[series][:k]))
        for year in CONFIG["folds"]["primary_years"]:
            table = tables[series]
            test = table[table.index.year == year]
            for lead in (1, 2, 3):
                train = usable_rows(table, lead, train_dates(table.index, [year]))
                methods = fit_methods(series, lead, train)
                for kind, k, draw, dark in scenarios:
                    for method, model in methods.items():
                        score, n = pnse_monsoon(test, predict(method, model, test, lead, dark), lead)
                        rows.append({"series": series, "fold_year": year, "lead": lead, "method": method, "kind": kind,
                                     "nodes_lost": k, "draw": draw, "dark_nodes": "+".join(dark), "pnse": score, "n": n})
        # rain products removed: ridge that uses rain and GloFAS, with those inputs hidden
        rain_table = rain_tables[series]
        for year in CONFIG["folds"]["primary_years"]:
            test = rain_table[rain_table.index.year == year]
            for lead in (1, 2, 3):
                train = usable_rows(rain_table, lead, train_dates(rain_table.index, [year]))
                model = Ridge(ALPHAS[f"{series}|{lead}"]).fit(train, lead)
                hidden = test.copy()
                hidden[[c for c in test.columns if "_rain" in c or "_glofas" in c]] = np.nan
                for label, data in (("with_rain_and_glofas", test), ("rain_and_glofas_removed", hidden)):
                    score, n = pnse_monsoon(test, model.predict_cfs(data, lead), lead)
                    rows.append({"series": series, "fold_year": year, "lead": lead, "method": "ridge_rain_inputs",
                                 "kind": label, "nodes_lost": 0, "draw": 0, "dark_nodes": "", "pnse": score, "n": n})
        print(f"{series} done at {time.perf_counter() - started:.0f}s", flush=True)
    results = pd.DataFrame(rows)
    results.to_csv(REPORT_DIR / "outage_scores.csv", index=False)
    curve = (results[results["kind"].isin(["none", "single", "random", "most_informative_first"])]
             .assign(kind=lambda d: d["kind"].replace({"none": "random", "single": "random"}))
             .groupby(["series", "fold_year", "method", "kind", "nodes_lost"])["pnse"].mean().reset_index())
    curve.to_csv(REPORT_DIR / "degradation_curves.csv", index=False)

    import matplotlib.pyplot as plt
    figure, axes = plt.subplots(2, 2, figsize=(11, 7), sharey=True)
    for row, series in enumerate(UPSTREAM):
        for column, year in enumerate(CONFIG["folds"]["primary_years"]):
            axis = axes[row, column]
            for (method, kind), part in curve[(curve["series"] == series) & (curve["fold_year"] == year)].groupby(["method", "kind"]):
                part = part.sort_values("nodes_lost")
                axis.plot(part["nodes_lost"], part["pnse"], marker="o", linestyle="-" if kind == "random" else "--",
                          label=f"{method}, {kind}")
            axis.axhline(0, color="black", linewidth=0.8)
            axis.set_title(f"{series}, {year} (mean over leads 1-3 of the stored curve)", fontsize=8)
            axis.set_xlabel("Upstream gauges lost")
            axis.set_ylabel("Persistence-NSE (monsoon)")
    axes[0, 0].legend(fontsize=5)
    reporting.save(figure, REPORT_DIR / "degradation_curves.png")
    print(f"E5 finished in {time.perf_counter() - started:.0f}s")
    sample = results[(results["lead"] == 2)].groupby(["series", "fold_year", "method", "kind", "nodes_lost"])["pnse"].mean()
    print(sample.unstack("method").round(2).to_string())


if __name__ == "__main__":
    main()
