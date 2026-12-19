"""River-flow virtual gauges (Track B). Three experiments, each with baselines, ML and DL models.

B1 outage: rebuild a WAPDA station's inflow on days its gauge is dark. Other WAPDA stations, GloFAS,
   IMERG and ERA5 are available. Leave-one-year-out (2022 H2 ... 2026). The station's other years are
   in training, as they would be for a gauge that went offline.
B2 ungauged: estimate WAPDA inflow at a station with no record at all (leave-one-station-out over the
   6 stations). The model learns a GloFAS correction from the other 5 stations.
B3 network: GloFAS discharge used as a dense stand-in for truth at 21 nodes. Estimate a held-out node
   from its graph neighbours (leave-one-node-out; train 2015-2021, test 2022-2026).

Run: python run_flow.py [b1|b2|b3 ...]
"""

import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel
from sklearn.linear_model import Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from torch import nn

from flow_data import HEADWATER_CATCHMENT, WAPDA_STATIONS, WAPDA_UPSTREAM, load_flow_tables, river_graph
from rain_data import RESULTS_DIR

torch.set_num_threads(4)
SEED = 0
SEQ_DAYS = 30
N_SEEDS = 3  # neural models average this many seeds; B3 uses 1 (21 folds)


# ---------------- metrics (cfs) ----------------

def flow_scores(obs, pred):
    obs, pred = np.asarray(obs, float), np.asarray(pred, float)
    nse = 1 - np.sum((pred - obs) ** 2) / np.sum((obs - obs.mean()) ** 2)
    log_nse = 1 - np.sum((np.log(pred) - np.log(obs)) ** 2) / np.sum((np.log(obs) - np.log(obs).mean()) ** 2)
    r = np.corrcoef(obs, pred)[0, 1]
    kge = 1 - np.sqrt((r - 1) ** 2 + (pred.std() / obs.std() - 1) ** 2 + (pred.mean() / obs.mean() - 1) ** 2)
    high = obs >= np.quantile(obs, 0.9)
    return {"nse": nse, "log_nse": log_nse, "kge": kge,
            "mape_pct": 100 * np.mean(np.abs(pred - obs) / obs),
            "high_flow_bias_pct": 100 * (pred[high].sum() - obs[high].sum()) / obs[high].sum()}


# ---------------- shared tabular models (predict a log-space target) ----------------

def fill(train_x, test_x):
    med = np.nanmedian(train_x, axis=0)
    med = np.where(np.isnan(med), 0, med)
    flags_tr, flags_te = np.isnan(train_x), np.isnan(test_x)
    keep = flags_tr.any(0) | flags_te.any(0)
    tr = np.concatenate([np.where(flags_tr, med, train_x), flags_tr[:, keep]], 1)
    te = np.concatenate([np.where(flags_te, med, test_x), flags_te[:, keep]], 1)
    return tr, te


def sk(model):
    def run(tr_x, tr_y, te_x, **_):
        a, b = fill(tr_x, te_x)
        return model().fit(a, tr_y).predict(b)
    return run


def lightgbm_model(tr_x, tr_y, te_x, **_):
    model = lgb.LGBMRegressor(n_estimators=500, learning_rate=0.03, num_leaves=31, min_child_samples=20,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=SEED, verbose=-1)
    return model.fit(tr_x, tr_y).predict(te_x)


def gpr_model(tr_x, tr_y, te_x, **_):
    a, b = fill(tr_x, te_x)
    scaler = StandardScaler().fit(a)
    rows = np.random.default_rng(SEED).choice(len(a), min(len(a), 1500), replace=False)
    kernel = 1.0 * RBF(length_scale=5.0) + WhiteKernel(0.1)
    model = GaussianProcessRegressor(kernel, normalize_y=True, random_state=SEED)
    return model.fit(scaler.transform(a[rows]), tr_y[rows]).predict(scaler.transform(b))


def mlp_model(tr_x, tr_y, te_x, **_):
    a, b = fill(tr_x, te_x)
    scaler = StandardScaler().fit(a)
    a, b = scaler.transform(a).astype(np.float32), scaler.transform(b).astype(np.float32)
    y_mean, y_std = tr_y.mean(), tr_y.std()
    preds = []
    for seed in range(N_SEEDS):
        torch.manual_seed(SEED + seed)
        net = nn.Sequential(nn.Linear(a.shape[1], 128), nn.GELU(), nn.Dropout(0.1), nn.Linear(128, 64), nn.GELU(),
                            nn.Linear(64, 1))
        preds.append(fit_torch(net, [a], (tr_y - y_mean) / y_std, [b], SEED + seed) * y_std + y_mean)
    return np.mean(preds, axis=0)


class SequenceNet(nn.Module):
    def __init__(self, n_seq, n_static, kind, d=64):
        super().__init__()
        self.kind = kind
        if kind == "lstm":
            self.core = nn.LSTM(n_seq, d, batch_first=True)
        elif kind == "gru":
            self.core = nn.GRU(n_seq, d, batch_first=True)
        elif kind == "tcn":
            self.core = nn.Sequential(nn.Conv1d(n_seq, d, 3, padding=2, dilation=1), nn.GELU(),
                                      nn.Conv1d(d, d, 3, padding=4, dilation=2), nn.GELU(),
                                      nn.Conv1d(d, d, 3, padding=8, dilation=4), nn.GELU())
        else:  # transformer
            self.proj = nn.Linear(n_seq, d)
            self.pos = nn.Parameter(torch.randn(1, SEQ_DAYS, d) * 0.02)
            self.core = nn.TransformerEncoder(nn.TransformerEncoderLayer(d, 4, 2 * d, 0.1, batch_first=True,
                                                                         norm_first=True), 2)
        self.head = nn.Sequential(nn.Linear(d + n_static, 64), nn.GELU(), nn.Linear(64, 1))

    def forward(self, seq, static):
        if self.kind in ("lstm", "gru"):
            last = self.core(seq)[0][:, -1]
        elif self.kind == "tcn":
            last = self.core(seq.transpose(1, 2))[:, :, SEQ_DAYS - 1]
        else:
            last = self.core(self.proj(seq) + self.pos)[:, -1]
        return self.head(torch.cat([last, static], 1))


def fit_torch(net, train_inputs, train_y, test_inputs, seed, epochs=60, patience=8):
    rng = np.random.default_rng(seed)
    n = len(train_y)
    val = rng.random(n) < 0.15
    tr_t = [torch.from_numpy(x[~val]) for x in train_inputs]
    va_t = [torch.from_numpy(x[val]) for x in train_inputs]
    y_tr = torch.from_numpy(train_y[~val].astype(np.float32))
    y_va = torch.from_numpy(train_y[val].astype(np.float32))
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-3)
    best, best_state, bad = np.inf, None, 0
    for _ in range(epochs):
        net.train()
        order = torch.from_numpy(rng.permutation(len(y_tr)))
        for i in range(0, len(order), 256):
            b = order[i:i + 256]
            loss = nn.functional.mse_loss(net(*[x[b] for x in tr_t]).squeeze(-1), y_tr[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            v = nn.functional.mse_loss(net(*va_t).squeeze(-1), y_va).item()
        if v < best:
            best, best_state, bad = v, {k: t.clone() for k, t in net.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= patience:
                break
    net.load_state_dict(best_state)
    net.eval()
    with torch.no_grad():
        return net(*[torch.from_numpy(x) for x in test_inputs]).squeeze(-1).numpy()


def sequence_model(kind):
    def run(tr_x, tr_y, te_x, tr_seq=None, te_seq=None, **_):
        a, b = fill(tr_x, te_x)
        scaler = StandardScaler().fit(a)
        a, b = scaler.transform(a).astype(np.float32), scaler.transform(b).astype(np.float32)
        s_mean = np.nanmean(tr_seq, axis=(0, 1))
        s_std = np.nanstd(tr_seq, axis=(0, 1)) + 1e-6
        prep = lambda s: np.concatenate([np.nan_to_num((s - s_mean) / s_std), np.isnan(s)], -1).astype(np.float32)
        sa, sb = prep(tr_seq), prep(te_seq)
        y_mean, y_std = tr_y.mean(), tr_y.std()
        preds = []
        for seed in range(N_SEEDS):
            torch.manual_seed(SEED + seed)
            net = SequenceNet(sa.shape[-1], a.shape[1], kind)
            preds.append(fit_torch(net, [sa, a], (tr_y - y_mean) / y_std, [sb, b], SEED + seed) * y_std + y_mean)
        return np.mean(preds, axis=0)
    return run


TABULAR_MODELS = {
    "ridge": sk(lambda: make_pipeline(StandardScaler(), Ridge(alpha=3.0))),
    "knn": sk(lambda: make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=15, weights="distance"))),
    "svr": sk(lambda: make_pipeline(StandardScaler(), SVR(C=3.0, epsilon=0.05))),
    "gaussian_process": gpr_model,
    "random_forest": sk(lambda: RandomForestRegressor(300, min_samples_leaf=3, max_features=0.5, n_jobs=-1,
                                                      random_state=SEED)),
    "extra_trees": sk(lambda: ExtraTreesRegressor(300, min_samples_leaf=3, max_features=0.7, n_jobs=-1,
                                                  random_state=SEED)),
    "lightgbm": lightgbm_model,
    "mlp": mlp_model,
    "lstm": sequence_model("lstm"),
    "gru": sequence_model("gru"),
    "tcn": sequence_model("tcn"),
    "transformer": sequence_model("transformer"),
}


# ---------------- feature helpers ----------------

def lagged(series: pd.Series, lags):
    return np.column_stack([series.shift(lag).to_numpy() for lag in lags])


def rolling_sum(series: pd.Series, days):
    return series.rolling(days, min_periods=1).sum().to_numpy()


def sequence_window(frame: pd.DataFrame, rows):
    """For each row index, the SEQ_DAYS days ending on that row: n x SEQ_DAYS x columns."""
    values = frame.to_numpy(np.float32)
    idx = np.asarray(rows)[:, None] - np.arange(SEQ_DAYS - 1, -1, -1)[None, :]
    out = values[np.clip(idx, 0, None)]
    out[idx < 0] = np.nan
    return out


def doy_features(index):
    doy = np.asarray(index.dayofyear)
    return np.column_stack([np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)])


def headwater_weather(t, catchment, index_len):
    temp = t["era5_temperature_c"][catchment]
    return np.column_stack([temp.to_numpy(), temp.rolling(7, min_periods=1).mean().to_numpy(),
                            t["era5_snow_depth_m"][catchment].to_numpy(),
                            rolling_sum(t["era5_snowfall_cm"][catchment], 3)])


# ---------------- B1 / B2: WAPDA stations ----------------

def station_block(t, station, use_other_stations):
    """Features for one WAPDA station on every day (rows = days)."""
    log = lambda frame: np.log(frame.clip(lower=1))
    glofas = log(t["glofas_cfs"][station])
    cols = [lagged(glofas, [0, 1, 3, 7]),
            rolling_sum(t["catchment_rain_mm"][station], 1)[:, None],
            rolling_sum(t["catchment_rain_mm"][station], 3)[:, None],
            rolling_sum(t["catchment_rain_mm"][station], 7)[:, None],
            rolling_sum(t["local_rain_mm"][station], 3)[:, None],
            headwater_weather(t, HEADWATER_CATCHMENT[station], len(glofas)),
            doy_features(glofas.index)]
    if use_other_stations == "slots":  # B1: every other station in a fixed slot
        for other in WAPDA_STATIONS:
            for var in ["inflow_cfs", "outflow_cfs"]:
                series = log(t[var][other]) if other != station else pd.Series(np.nan, index=glofas.index)
                cols.append(lagged(series, [0, 1, 2]))
    else:  # B2: only physically upstream observed outflow, as a sum (transferable between stations)
        ups = WAPDA_UPSTREAM[station]
        total = sum(t["outflow_cfs"][u] for u in ups) if ups else pd.Series(np.nan, index=glofas.index)
        cols.append(lagged(log(total), [0, 1, 2]))
        cols.append(np.full((len(glofas), 1), float(len(ups))))
    seq_frame = pd.DataFrame({"glofas": glofas, "rain": t["catchment_rain_mm"][station],
                              "temp": t["era5_temperature_c"][HEADWATER_CATCHMENT[station]]})
    return np.column_stack(cols), seq_frame


def run_station_experiment(t, experiment):
    target_log = np.log(t["inflow_cfs"][WAPDA_STATIONS].clip(lower=1))
    days = t["inflow_cfs"].index
    blocks = []
    for s_i, station in enumerate(WAPDA_STATIONS):
        x, seq_frame = station_block(t, station, "slots" if experiment == "b1" else "upstream")
        rows = np.flatnonzero(target_log[station].notna().to_numpy())
        if experiment == "b1":
            x = np.column_stack([x, np.tile(np.eye(len(WAPDA_STATIONS))[s_i], (len(x), 1))])
        glofas_log = np.log(t["glofas_cfs"][station].clip(lower=1)).to_numpy()
        blocks.append(pd.DataFrame({"station": station, "row": rows, "year": days[rows].year,
                                    "date": days[rows], "y_log": target_log[station].to_numpy()[rows],
                                    "glofas_log": glofas_log[rows]}).assign(
            x=list(x[rows]), seq=list(sequence_window(seq_frame, rows))))
    samples = pd.concat(blocks, ignore_index=True)
    samples = samples[samples["glofas_log"].notna()].reset_index(drop=True)
    X = np.stack(samples["x"].to_numpy())
    SEQ = np.stack(samples["seq"].to_numpy())
    # B2 learns the GloFAS correction (log ratio), so it transfers between stations of different size
    y = samples["y_log"].to_numpy() - (samples["glofas_log"].to_numpy() if experiment == "b2" else 0)
    groups = samples["year"].to_numpy() if experiment == "b1" else samples["station"].to_numpy()

    preds = {}
    for name, model in TABULAR_MODELS.items():
        start = time.time()
        out = np.zeros(len(samples))
        for group in np.unique(groups):
            te = groups == group
            out[te] = model(X[~te], y[~te], X[te], tr_seq=SEQ[~te], te_seq=SEQ[te])
        preds[name] = out + (samples["glofas_log"].to_numpy() if experiment == "b2" else 0)
        print(f"  {experiment} {name}: {time.time() - start:.0f}s", flush=True)

    # baselines
    preds["glofas_raw"] = samples["glofas_log"].to_numpy()
    bias = np.zeros(len(samples))
    clim = np.zeros(len(samples))
    for group in np.unique(groups):
        te = groups == group
        tr = ~te
        if experiment == "b1":  # per-station mean log bias from the station's other years
            for station in WAPDA_STATIONS:
                m_te, m_tr = te & (samples["station"] == station), tr & (samples["station"] == station)
                bias[m_te] = (samples["y_log"] - samples["glofas_log"])[m_tr].mean()
                doy_mean = samples[m_tr].groupby(samples["date"][m_tr].dt.dayofyear)["y_log"].mean()
                clim[m_te] = samples["date"][m_te].dt.dayofyear.map(doy_mean).fillna(samples["y_log"][m_tr].mean())
        else:  # median log bias of the other stations
            bias[te] = np.median((samples["y_log"] - samples["glofas_log"])[tr])
    preds["glofas_bias_corrected"] = samples["glofas_log"].to_numpy() + bias
    if experiment == "b1":
        preds["doy_climatology"] = clim
    return samples, preds


# ---------------- B3: GloFAS along the river graph ----------------

def run_network_experiment(t):
    global N_SEEDS
    N_SEEDS = 1
    edges, cells = river_graph()
    q = t["glofas_cfs"]
    nodes = list(cells.index)
    area = cells["upstream_area_km2"]
    log = lambda s: np.log(s.clip(lower=1))
    days = q.index
    blocks = []
    for node in nodes:
        ups = edges.loc[edges["downstream_node_id"] == node, "upstream_node_id"].tolist()
        downs = edges.loc[edges["upstream_node_id"] == node, "downstream_node_id"].tolist()
        up_sum = sum(q[u] for u in ups) if ups else pd.Series(np.nan, index=days)
        up_area = sum(area[u] for u in ups) if ups else np.nan
        down = q[downs[0]] if downs else pd.Series(np.nan, index=days)
        down_area = area[downs[0]] if downs else np.nan
        x = np.column_stack([
            lagged(log(up_sum), [0, 1, 2, 3]), lagged(log(down), [-0, 1, 2, 3]),
            np.full(len(days), np.log(area[node])), np.full(len(days), np.log(area[node] / up_area)),
            np.full(len(days), np.log(area[node] / down_area)), np.full(len(days), float(len(ups))),
            rolling_sum(t["local_rain_mm"][node], 1), rolling_sum(t["local_rain_mm"][node], 3),
            rolling_sum(t["catchment_rain_mm"][node], 3), rolling_sum(t["catchment_rain_mm"][node], 7),
            doy_features(days)])
        seq_frame = pd.DataFrame({"up": log(up_sum), "down": log(down), "rain": t["local_rain_mm"][node]})
        rows = np.flatnonzero(q[node].notna().to_numpy() & (np.asarray(days.year) <= 2026))
        area_up = np.exp(np.log(up_sum) + np.log(area[node] / up_area)) if ups else None
        area_down = down * area[node] / down_area if downs else None
        blocks.append(pd.DataFrame({"node": node, "date": days[rows], "y_log": log(q[node]).to_numpy()[rows],
                                    "area_ratio_upstream": log(area_up).to_numpy()[rows] if ups else np.nan,
                                    "area_ratio_downstream": log(area_down).to_numpy()[rows] if downs else np.nan})
                      .assign(x=list(x[rows]), seq=list(sequence_window(seq_frame, rows))))
    samples = pd.concat(blocks, ignore_index=True)
    X = np.stack(samples["x"].to_numpy())
    SEQ = np.stack(samples["seq"].to_numpy())
    y = samples["y_log"].to_numpy()
    is_train_year = (samples["date"].dt.year <= 2021).to_numpy()

    preds = {}
    for name, model in TABULAR_MODELS.items():
        start = time.time()
        out = np.full(len(samples), np.nan)
        for node in nodes:
            te = (samples["node"] == node).to_numpy() & ~is_train_year
            tr = (samples["node"] != node).to_numpy() & is_train_year
            out[te] = model(X[tr], y[tr], X[te], tr_seq=SEQ[tr], te_seq=SEQ[te])
        preds[name] = out
        print(f"  b3 {name}: {time.time() - start:.0f}s", flush=True)
    preds["area_ratio_upstream"] = samples["area_ratio_upstream"].to_numpy()
    preds["area_ratio_downstream"] = samples["area_ratio_downstream"].to_numpy()
    both = samples[["area_ratio_upstream", "area_ratio_downstream"]].to_numpy()
    preds["area_ratio_best_available"] = np.where(np.isnan(both[:, 0]), both[:, 1], both[:, 0])
    keep = ~is_train_year
    return samples[keep].reset_index(drop=True), {k: v[keep] for k, v in preds.items()}


# ---------------- scoring ----------------

def score_experiment(experiment, samples, preds, group_col):
    rows = []
    for name, pred_log in preds.items():
        frame = samples.assign(obs=np.exp(samples["y_log"]), pred=np.exp(pred_log))
        frame = frame[np.isfinite(frame["pred"])]
        for group, part in frame.groupby(group_col):
            if len(part) < 30:
                continue
            rows.append({"experiment": experiment, "model": name, group_col: group,
                         **flow_scores(part["obs"], part["pred"])})
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS_DIR / f"flow_{experiment}_by_{group_col}.csv", index=False)
    summary = (table.groupby("model")[["nse", "log_nse", "kge", "mape_pct", "high_flow_bias_pct"]]
               .median().sort_values("nse", ascending=False))
    summary.to_csv(RESULTS_DIR / f"flow_{experiment}_summary.csv")
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(f"\n== {experiment}: median over {group_col} ==\n{summary}\n", flush=True)
        if experiment != "b3":
            print(table.pivot(index="model", columns=group_col, values="nse").loc[summary.index].round(3))
    pd.to_pickle((samples.drop(columns=["x", "seq"]), preds), RESULTS_DIR / f"flow_{experiment}_predictions.pkl")


def main(experiments):
    RESULTS_DIR.mkdir(exist_ok=True)
    t = load_flow_tables()
    for experiment in experiments:
        if experiment in ("b1", "b2"):
            samples, preds = run_station_experiment(t, experiment)
            score_experiment(experiment, samples, preds, "station")
        else:
            samples, preds = run_network_experiment(t)
            score_experiment(experiment, samples, preds, "node")


if __name__ == "__main__":
    main(sys.argv[1:] or ["b1", "b2", "b3"])
