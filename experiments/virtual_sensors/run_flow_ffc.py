"""Track B rerun on the FFC nodes: the three flow virtual-gauge experiments with measured flow at 19 nodes.

Same designs, features and models as run_flow.py; the truth is now FFC measured inflow instead of WAPDA (6 nodes)
or GloFAS (B3). Zero-inflow days (33 of about 20,000) are not scored, because the scores take logs.

B1_ffc outage:    rebuild a node's inflow while its gauge is dark. Leave-one-season-out over the 8 seasons;
                  the node's other seasons and every other node's measured flow are in training.
B2_ffc ungauged:  a node with no record at all. Leave-one-node-out over 19 nodes; learns a GloFAS correction
                  from the other 18, with the measured flow arriving from upstream as an input.
B3_ffc network:   a held-out node from its measured neighbours only (nearest measured node upstream on each
                  branch and downstream). Leave-one-node-out; train 2015-2021, test 2022-2023.

The four sequence networks of run_flow.py (LSTM, GRU, TCN, transformer) are left out: they never came first in
the original B1-B3 and took about 90% of the run time.

Run: python run_flow_ffc.py [b1|b2|b3 ...]
"""

import sys
import time

import numpy as np
import pandas as pd

import run_flow
from ffc_flow_data import HEADWATER_CATCHMENT, SEASONS, ffc_nodes, in_season, load_ffc_tables, measured_neighbours
from run_flow import doy_features, lagged, rolling_sum, score_experiment

MODELS = {name: run_flow.TABULAR_MODELS[name] for name in
          ["ridge", "knn", "svr", "gaussian_process", "random_forest", "extra_trees", "lightgbm", "mlp"]}


def log(frame):
    return np.log(frame.clip(lower=1))


def weather(t, node, days):
    catchment = HEADWATER_CATCHMENT.get(node)
    if catchment is None:
        return np.full((len(days), 4), np.nan)
    temp = t["era5_temperature_c"][catchment]
    return np.column_stack([temp.to_numpy(), temp.rolling(7, min_periods=1).mean().to_numpy(),
                            t["era5_snow_depth_m"][catchment].to_numpy(),
                            rolling_sum(t["era5_snowfall_cm"][catchment], 3)])


def own_inputs(t, node):
    """GloFAS, rain, weather and season at one node, as in run_flow.station_block."""
    days = t["glofas_cfs"].index
    return np.column_stack([lagged(log(t["glofas_cfs"][node]), [0, 1, 3, 7]),
                            rolling_sum(t["catchment_rain_mm"][node], 1)[:, None],
                            rolling_sum(t["catchment_rain_mm"][node], 3)[:, None],
                            rolling_sum(t["catchment_rain_mm"][node], 7)[:, None],
                            rolling_sum(t["local_rain_mm"][node], 3)[:, None],
                            weather(t, node, days), doy_features(days)])


def upstream_flow(t, ups):
    """Measured flow arriving from the nearest measured node on each upstream branch (summed)."""
    days = t["glofas_cfs"].index
    if not ups:
        return pd.Series(np.nan, index=days)
    return sum(t["ffc_passing_cfs"][u] for u in ups)


def scored_rows(t, node):
    inflow = t["ffc_inflow_cfs"][node]
    keep = in_season(inflow.index).to_numpy() & (inflow > 0).to_numpy() & t["glofas_cfs"][node].notna().to_numpy()
    return np.flatnonzero(keep)


def sample_frame(t, node, rows, x, extra=None):
    days = t["glofas_cfs"].index
    frame = pd.DataFrame({"station": node, "node": node, "row": rows, "date": days[rows], "year": days[rows].year,
                          "y_log": log(t["ffc_inflow_cfs"][node]).to_numpy()[rows],
                          "glofas_log": log(t["glofas_cfs"][node]).to_numpy()[rows], **(extra or {})})
    return frame.assign(x=list(x[rows]), seq=None)  # run_flow.score_experiment drops a "seq" column


def run_models(X, y, groups, train_mask_for, offset, experiment):
    preds = {}
    for name, model in MODELS.items():
        start = time.time()
        out = np.full(len(y), np.nan)
        for group in np.unique(groups):
            train, test = train_mask_for(group)
            if test.any():
                out[test] = model(X[train], y[train], X[test])
        preds[name] = out + offset
        print(f"  {experiment} {name}: {time.time() - start:.0f}s", flush=True)
    return preds


# ---------------- B1 and B2 ----------------

def run_station_experiment(t, experiment):
    nodes = ffc_nodes(t)
    ups, _, _ = measured_neighbours(nodes)
    blocks = []
    for i, node in enumerate(nodes):
        x = own_inputs(t, node)
        if experiment == "b1_ffc":  # every other node's measured inflow and outflow in a fixed slot, plus the node's id
            days = t["glofas_cfs"].index
            for other in nodes:
                for variable in ["ffc_inflow_cfs", "ffc_outflow_cfs"]:
                    series = log(t[variable][other]) if other != node else pd.Series(np.nan, index=days)
                    x = np.column_stack([x, lagged(series, [0, 1, 2])])
            x = np.column_stack([x, np.tile(np.eye(len(nodes))[i], (len(x), 1))])
        else:  # only the measured flow arriving from upstream, as a sum, so the correction transfers between nodes
            x = np.column_stack([x, lagged(log(upstream_flow(t, ups[node])), [0, 1, 2]),
                                 np.full((len(x), 1), float(len(ups[node])))])
        blocks.append(sample_frame(t, node, scored_rows(t, node), x))
    samples = pd.concat(blocks, ignore_index=True)
    X = np.stack(samples["x"].to_numpy())
    glofas = samples["glofas_log"].to_numpy()
    if experiment == "b1_ffc":
        groups = samples["year"].to_numpy()
        preds = run_models(X, samples["y_log"].to_numpy(), groups, lambda g: (groups != g, groups == g), 0, experiment)
    else:
        groups = samples["node"].to_numpy()
        preds = run_models(X, samples["y_log"].to_numpy() - glofas, groups, lambda g: (groups != g, groups == g), glofas,
                           experiment)

    preds["glofas_raw"] = glofas
    bias, clim = np.zeros(len(samples)), np.zeros(len(samples))
    error = samples["y_log"] - samples["glofas_log"]
    for group in np.unique(groups):
        test = groups == group
        if experiment == "b1_ffc":  # the node's own other seasons
            for node in nodes:
                te, tr = test & (samples["node"] == node).to_numpy(), ~test & (samples["node"] == node).to_numpy()
                if te.any():
                    bias[te] = error[tr].mean()
                    doy_mean = samples[tr].groupby(samples["date"][tr].dt.dayofyear)["y_log"].mean()
                    clim[te] = samples["date"][te].dt.dayofyear.map(doy_mean).fillna(samples["y_log"][tr].mean())
        else:  # the median correction of the other nodes
            bias[test] = np.median(error[~test])
    preds["glofas_bias_corrected"] = glofas + bias
    if experiment == "b1_ffc":
        preds["doy_climatology"] = clim
    return samples, preds


# ---------------- B3 ----------------

def run_network_experiment(t):
    nodes = ffc_nodes(t)
    ups, downs, area = measured_neighbours(nodes)
    days = t["glofas_cfs"].index
    blocks = []
    for node in nodes:
        up_sum = upstream_flow(t, ups[node])
        up_area = sum(area[u] for u in ups[node]) if ups[node] else np.nan
        down = t["ffc_inflow_cfs"][downs[node]] if downs[node] else pd.Series(np.nan, index=days)
        down_area = area[downs[node]] if downs[node] else np.nan
        x = np.column_stack([
            lagged(log(up_sum), [0, 1, 2, 3]), lagged(log(down), [0, 1, 2, 3]),
            np.full(len(days), np.log(area[node])), np.full(len(days), np.log(area[node] / up_area)),
            np.full(len(days), np.log(area[node] / down_area)), np.full(len(days), float(len(ups[node]))),
            rolling_sum(t["local_rain_mm"][node], 1), rolling_sum(t["local_rain_mm"][node], 3),
            rolling_sum(t["catchment_rain_mm"][node], 3), rolling_sum(t["catchment_rain_mm"][node], 7),
            doy_features(days)])
        rows = scored_rows(t, node)
        area_up = log(up_sum * area[node] / up_area).to_numpy()[rows] if ups[node] else np.nan
        area_down = log(down * area[node] / down_area).to_numpy()[rows] if downs[node] else np.nan
        blocks.append(sample_frame(t, node, rows, x, {"area_ratio_upstream": area_up, "area_ratio_downstream": area_down}))
    samples = pd.concat(blocks, ignore_index=True)
    X = np.stack(samples["x"].to_numpy())
    node_of = samples["node"].to_numpy()
    is_train_year = (samples["year"] <= 2021).to_numpy()
    preds = run_models(X, samples["y_log"].to_numpy(), node_of,
                       lambda n: ((node_of != n) & is_train_year, (node_of == n) & ~is_train_year), 0, "b3_ffc")
    preds["glofas_raw"] = samples["glofas_log"].to_numpy()
    preds["area_ratio_upstream"] = samples["area_ratio_upstream"].to_numpy()
    preds["area_ratio_downstream"] = samples["area_ratio_downstream"].to_numpy()
    both = samples[["area_ratio_upstream", "area_ratio_downstream"]].to_numpy()
    preds["area_ratio_best_available"] = np.where(np.isnan(both[:, 0]), both[:, 1], both[:, 0])
    keep = ~is_train_year
    return samples[keep].reset_index(drop=True), {k: v[keep] for k, v in preds.items()}


def main(experiments):
    t = load_ffc_tables()
    print(f"FFC nodes: {len(ffc_nodes(t))}, seasons: {SEASONS}", flush=True)
    for experiment in experiments:
        if experiment in ("b1", "b2"):
            samples, preds = run_station_experiment(t, f"{experiment}_ffc")
            score_experiment(f"{experiment}_ffc", samples, preds, "station")
        else:
            samples, preds = run_network_experiment(t)
            score_experiment("b3_ffc", samples, preds, "node")


if __name__ == "__main__":
    main(sys.argv[1:] or ["b1", "b2", "b3"])
