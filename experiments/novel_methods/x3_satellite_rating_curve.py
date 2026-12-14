"""X3: Sentinel-1 water area as a river-flow gauge (a "rating curve from space").

For each reach that starts at a WAPDA station, the station's measured outflow is the flow through the reach.
On days with a full-coverage Sentinel-1 scene we ask:
1. Does reach water area track measured flow better than GloFAS does? (Spearman rank correlation)
2. Gauged rating curve: fit log Q = a + b log A on the other years, predict the held-out year (leave-one-year-out).
   Compared with GloFAS given the same freedom (log Q = a + b log G), and with both together.
3. Ungauged rating curve: one curve shared by all reaches, fitted with this reach left out. Area and flow are
   scaled by the reach's own median water area and median GloFAS flow, which an ungauged reach does have.
   Compared with raw GloFAS, the B2 situation where GloFAS failed below dams.

Scores: NSE and KGE on log flow is not used; NSE is on flow in cfs, plus Spearman. Only scenes with
covered_fraction > 0.95 are used. Flow is the WAPDA outflow on the scene date (daily mean).

Run from this folder: python x3_satellite_rating_curve.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from flow_data import OBS_FILE, load_flow_tables  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x3"
DERIVED = Path("C:/Darya/data/derived/novel_methods")
MIN_COVERAGE = 0.95
# reach -> (WAPDA station whose outflow enters the reach, kind of reach)
REACHES = {
    "tarbela_ghazi_barotha": ("tarbela", "dam pond"),
    "ghazi_barotha_jinnah": ("ghazi_barotha", "below dam"),
    "warsak_nowshera": ("warsak", "below dam"),
    "nowshera_jinnah": ("warsak", "river, plus Swat inflow"),
    "jinnah_chashma": ("jinnah", "below barrage"),
    "chashma_taunsa": ("chashma", "below barrage"),
    "mangla_rasul": ("mangla", "below dam"),
}


def load_scenes() -> pd.DataFrame:
    obs = pd.read_csv(OBS_FILE, low_memory=False, usecols=["date", "node_id", "variable", "value", "source"])
    s1 = obs[obs["source"] == "sentinel1_edge_otsu_v1"]
    wide = s1.pivot_table(index=["node_id", "date"], columns="variable", values="value").reset_index()
    wide["date"] = pd.to_datetime(wide["date"])
    return wide[wide["covered_fraction"] > MIN_COVERAGE]


def build_table() -> pd.DataFrame:
    tables = load_flow_tables()
    scenes = load_scenes()
    rows = []
    for reach, (station, kind) in REACHES.items():
        part = scenes[scenes["node_id"] == reach].set_index("date")
        frame = pd.DataFrame({
            "reach": reach, "kind": kind, "station": station,
            "area_km2": part["water_area_km2"],
            "flow_cfs": tables["outflow_cfs"][station].reindex(part.index),
            "glofas_cfs": tables["glofas_cfs"][station].reindex(part.index),
            # an ungauged reach still has its own Sentinel-1 and GloFAS climatology (whole record)
            "area_median_km2": scenes.loc[scenes["node_id"] == reach, "water_area_km2"].median(),
            "glofas_median_cfs": tables["glofas_cfs"][station].median(),
        })
        rows.append(frame.reset_index())
    table = pd.concat(rows, ignore_index=True)
    table = table.dropna(subset=["area_km2", "flow_cfs", "glofas_cfs"])
    table = table[(table["flow_cfs"] > 0) & (table["area_km2"] > 0)]
    table["year"] = table["date"].dt.year
    return table


def nse(obs, pred):
    return 1 - ((obs - pred) ** 2).sum() / ((obs - obs.mean()) ** 2).sum()


def fit_predict(train, test, inputs):
    """Least squares on log flow. inputs: column names, logged."""
    X_train = np.column_stack([np.ones(len(train))] + [np.log(train[c]) for c in inputs])
    X_test = np.column_stack([np.ones(len(test))] + [np.log(test[c]) for c in inputs])
    coef, *_ = np.linalg.lstsq(X_train, np.log(train["flow_cfs"]), rcond=None)
    return np.exp(X_test @ coef)


def gauged(table):
    """Leave-one-year-out within each reach."""
    out = []
    for reach, part in table.groupby("reach"):
        part = part.copy()
        for name, inputs in {"area": ["area_km2"], "glofas": ["glofas_cfs"], "area+glofas": ["area_km2", "glofas_cfs"]}.items():
            pred = pd.Series(np.nan, index=part.index)
            for year in part["year"].unique():
                train, test = part[part["year"] != year], part[part["year"] == year]
                if len(train) >= 10:
                    pred[test.index] = fit_predict(train, test, inputs)
            part[f"pred_{name}"] = pred
        out.append(part)
    return pd.concat(out)


def ungauged(table):
    """One shared, scaled curve; leave-one-reach-out. log(Q/Gmed) = a + b log(A/Amed) [+ c log(G/Gmed)]."""
    table = table.copy()
    table["area_scaled"] = table["area_km2"] / table["area_median_km2"]
    table["glofas_scaled"] = table["glofas_cfs"] / table["glofas_median_cfs"]
    table["flow_scaled"] = table["flow_cfs"] / table["glofas_median_cfs"]
    for name, inputs in {"area": ["area_scaled"], "area+glofas": ["area_scaled", "glofas_scaled"],
                         "glofas": ["glofas_scaled"]}.items():
        table[f"ungauged_{name}"] = np.nan
        for reach in table["reach"].unique():
            train, test = table[table["reach"] != reach], table[table["reach"] == reach]
            X_train = np.column_stack([np.ones(len(train))] + [np.log(train[c]) for c in inputs])
            X_test = np.column_stack([np.ones(len(test))] + [np.log(test[c]) for c in inputs])
            coef, *_ = np.linalg.lstsq(X_train, np.log(train["flow_scaled"]), rcond=None)
            table.loc[test.index, f"ungauged_{name}"] = np.exp(X_test @ coef) * test["glofas_median_cfs"]
    return table


def score(table):
    rows = []
    for reach, part in table.groupby("reach"):
        row = {"reach": reach, "kind": part["kind"].iloc[0], "scenes": len(part),
               "spearman_area": spearmanr(part["area_km2"], part["flow_cfs"]).statistic,
               "spearman_glofas": spearmanr(part["glofas_cfs"], part["flow_cfs"]).statistic,
               "nse_glofas_raw": nse(part["flow_cfs"], part["glofas_cfs"])}
        for column in ["pred_area", "pred_glofas", "pred_area+glofas", "ungauged_area", "ungauged_glofas",
                       "ungauged_area+glofas"]:
            ok = part[column].notna()
            row[f"nse_{column}"] = nse(part.loc[ok, "flow_cfs"], part.loc[ok, column])
        rows.append(row)
    return pd.DataFrame(rows)


def bootstrap_nse_gain(table, candidate, baseline, n_boot=2000, seed=0):
    """95% interval of NSE(candidate) - NSE(baseline) per reach, resampling scenes."""
    rng = np.random.default_rng(seed)
    rows = []
    for reach, part in table.groupby("reach"):
        part = part.dropna(subset=[candidate, baseline])
        obs, a, b = part["flow_cfs"].to_numpy(), part[candidate].to_numpy(), part[baseline].to_numpy()
        gains = []
        for _ in range(n_boot):
            i = rng.integers(0, len(obs), len(obs))
            gains.append(nse(obs[i], a[i]) - nse(obs[i], b[i]))
        rows.append({"reach": reach, "candidate": candidate, "baseline": baseline,
                     "nse_gain": nse(obs, a) - nse(obs, b),
                     "ci_low": np.quantile(gains, 0.025), "ci_high": np.quantile(gains, 0.975)})
    return pd.DataFrame(rows)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    table = ungauged(gauged(build_table()))
    DERIVED.mkdir(parents=True, exist_ok=True)
    table.to_csv(DERIVED / "x3_scenes_with_predictions.csv", index=False)
    scores = score(table)
    scores.to_csv(RESULTS / "scores_by_reach.csv", index=False)
    gains = pd.concat([bootstrap_nse_gain(table, "pred_area+glofas", "pred_glofas"),
                       bootstrap_nse_gain(table, "pred_area", "pred_glofas")])
    gains.to_csv(RESULTS / "nse_gain_intervals.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.2f}".format):
        print(scores.to_string(index=False))
        print(gains.to_string(index=False))


if __name__ == "__main__":
    main()
