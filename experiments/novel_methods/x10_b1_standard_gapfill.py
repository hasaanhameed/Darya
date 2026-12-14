"""X10: B1 (refill a dark WAPDA gauge) against a standard hydrology gap-filling method, over several seeds.

B1 reached NSE 0.94 (MLP, SVR) against 0.50 for raw GloFAS. A reviewer will ask how it compares with the
standard way hydrologists fill gaps from neighbouring gauges, and whether 0.94 depends on one random seed.

Standard methods, on exactly B1's rows and folds (leave-one-year-out, all in log flow):
- move1: MOVE.1 record extension (Hirsch 1982, used by USGS). Pick the donor series most correlated with the
  target in the training years; y = mean_y + (sd_y / sd_x) * (x - mean_x), fitted on days both exist. Donors are
  the other WAPDA stations' inflow and outflow at lags 0-2 days, and the station's own GloFAS. On a test day the
  best donor that has a value is used.
- donor_regression: the same, with an ordinary least-squares line instead of MOVE.1's variance-keeping line.
B1 models re-run with 5 seeds: svr (no randomness, one run), extra_trees and mlp.

Score: NSE per station (cfs), median over the 6 stations, as in B1.
Run from this folder: python x10_b1_standard_gapfill.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
import run_flow  # noqa: E402
from flow_data import WAPDA_STATIONS, load_flow_tables  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x10"
SEEDS = [0, 3, 6, 9, 12]  # neural models average 3 seeds starting here, so the sets do not overlap
MIN_OVERLAP_DAYS = 60
LAGS = [0, 1, 2]


def donor_table(t, station):
    """Log donor series for one station, one column per donor."""
    log = lambda s: np.log(s.clip(lower=1))
    cols = {"glofas_own": log(t["glofas_cfs"][station])}
    for other in WAPDA_STATIONS:
        if other == station:
            continue
        for var in ["inflow_cfs", "outflow_cfs"]:
            for lag in LAGS:
                cols[f"{other}_{var}_lag{lag}"] = log(t[var][other]).shift(lag)
    return pd.DataFrame(cols)


def donor_fill(samples, t, method):
    """MOVE.1 or OLS from the best available donor, leave-one-year-out."""
    pred = np.full(len(samples), np.nan)
    for station in WAPDA_STATIONS:
        donors = donor_table(t, station)
        is_station = (samples["station"] == station).to_numpy()
        for year in samples.loc[is_station, "year"].unique():
            train = is_station & (samples["year"] != year).to_numpy()
            test = is_station & (samples["year"] == year).to_numpy()
            y_train = pd.Series(samples.loc[train, "y_log"].to_numpy(), index=samples.loc[train, "date"])
            fits = []
            for name, x in donors.items():
                both = pd.concat([y_train, x.reindex(y_train.index)], axis=1).dropna()
                if len(both) < MIN_OVERLAP_DAYS:
                    continue
                y, xs = both.iloc[:, 0], both.iloc[:, 1]
                r = np.corrcoef(xs, y)[0, 1]
                slope = (y.std() / xs.std()) * np.sign(r) if method == "move1" else r * y.std() / xs.std()
                fits.append((r, name, y.mean(), xs.mean(), slope))
            fits.sort(reverse=True)
            test_dates = samples.loc[test, "date"]
            out = np.full(test.sum(), np.nan)
            for r, name, my, mx, slope in fits:  # best donor first, then fall back
                x = donors[name].reindex(test_dates).to_numpy()
                todo = np.isnan(out) & ~np.isnan(x)
                out[todo] = my + slope * (x[todo] - mx)
            pred[test] = out
    return pred


def station_nse(samples, pred_log):
    rows = []
    frame = samples.assign(obs=np.exp(samples["y_log"]), pred=np.exp(pred_log))
    for station, part in frame.groupby("station"):
        part = part[np.isfinite(part["pred"])]
        coverage = len(part) / (frame["station"] == station).sum()
        rows.append({"station": station, "nse": run_flow.flow_scores(part["obs"], part["pred"])["nse"],
                     "coverage": coverage})
    return pd.DataFrame(rows)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    t = load_flow_tables()
    chosen = {name: run_flow.TABULAR_MODELS[name] for name in ["svr", "extra_trees", "mlp"]}
    rows = []
    for i, seed in enumerate(SEEDS):
        run_flow.SEED = seed
        run_flow.TABULAR_MODELS = chosen if i == 0 else {k: v for k, v in chosen.items() if k != "svr"}
        samples, preds = run_flow.run_station_experiment(t, "b1")
        if i == 0:
            preds["move1"] = donor_fill(samples, t, "move1")
            preds["donor_regression"] = donor_fill(samples, t, "ols")
        for name, pred in preds.items():
            rows.append(station_nse(samples, pred).assign(model=name, seed=seed))
    table = pd.concat(rows, ignore_index=True)
    table.to_csv(RESULTS / "nse_by_station_and_seed.csv", index=False)
    per_seed = table.groupby(["model", "seed"])["nse"].median().reset_index()
    summary = per_seed.groupby("model")["nse"].agg(["mean", "min", "max", "count"]).sort_values("mean",
                                                                                               ascending=False)
    summary.columns = ["median_nse_mean_over_seeds", "min_over_seeds", "max_over_seeds", "seeds"]
    summary.to_csv(RESULTS / "summary.csv")
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(summary)
        print(table[table["seed"] == 0].pivot(index="model", columns="station", values="nse"))


if __name__ == "__main__":
    main()
