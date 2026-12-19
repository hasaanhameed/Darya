"""X7: probability of heavy rain at an ungauged site (indicator kriging).

Flood support needs "how likely is >= 20 mm here today?", not just a best-guess amount. X1 showed that heavy rain
is shared over a much shorter distance than ordinary rain (chi_99 = 0.60 at 0-5 km, 0.30 at 5-10 km). So the
best weights for a heavy-rain probability should differ from the best weights for an amount.

Methods, for thresholds T = 10, 20 and 50 mm, scored on hidden gauges (5 station folds, test days 2010-2015):
- nearest: 1 if the nearest visible gauge reached T, else 0.
- neighbour_fraction: share of the 5 nearest visible gauges that reached T.
- amount_logistic: logistic regression on the nested-kriging amount (X1b) and its error scale (X6),
  fitted on leave-one-out estimates at visible gauges on training days. The usual "amount, then a threshold" route.
- indicator_kriging: ordinary kriging of the 0/1 series "rain >= T", with its own correlogram per season
  (monsoon Jun-Sep, other months), fitted on visible gauges' training days. Clipped to [0, 1].
- indicator_logistic: logistic recalibration of indicator kriging, with the amount features added. Fitted the
  same way as amount_logistic.

Scores: Brier skill score against the training-period monthly base rate at visible gauges, ROC AUC, and mean
forecast vs observed frequency. A paired day-block bootstrap gives the Brier difference between the best method
and amount_logistic.

amount_logistic_season / indicator_logistic_season: the same calibrations fitted separately for the monsoon
(Jun-Sep) and the other months, because one calibration under-forecast monsoon heavy rain.

Run from this folder: python x7_heavy_rain_probability.py [variant]   (default main; seed1-seed4 for other folds)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import N_FOLDS, load_rain_data, test_targets  # noqa: E402
from run_rain_classic import projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, nested  # noqa: E402
from x6_same_day_conformal import kriging_with_variance  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x7"
THRESHOLDS_MM = [10, 20, 50]
K_NEIGHBOURS = 15
MONSOON = [6, 7, 8, 9]
BOOTSTRAPS = 1000


def season_of(months):
    return np.where(np.isin(months, MONSOON), "monsoon", "other")


def fit_indicator_correlograms(data, visible, threshold):
    """rho(d) = (1 - nugget) * exp(-d / range_km) for the 0/1 series rain >= threshold, per season."""
    idx = np.flatnonzero(visible)
    dist = data.distance_km[np.ix_(idx, idx)]
    upper = np.triu_indices(len(idx), k=1)
    seasons = season_of(data.dates.month.to_numpy())
    params = {}
    for season in ["monsoon", "other"]:
        block = data.rain[np.ix_(data.is_train_day & (seasons == season), idx)]
        indicator = pd.DataFrame(np.where(np.isnan(block), np.nan, (block >= threshold).astype(float)))
        corr = indicator.corr(min_periods=200).to_numpy()[upper]
        ok = ~np.isnan(corr)
        model = lambda x, nugget, range_km: (1 - nugget) * np.exp(-x / range_km)
        (nugget, range_km), _ = curve_fit(model, dist[upper][ok], corr[ok], p0=[0.5, 50],
                                          bounds=([0, 1], [0.99, 5000]))
        params[season] = (nugget, range_km)
    return params


def indicator_kriging(xy_neigh, indicators, xy_target, nugget, range_km):
    n, k, _ = xy_neigh.shape
    d_nn = np.linalg.norm(xy_neigh[:, :, None, :] - xy_neigh[:, None, :, :], axis=-1)
    d_nt = np.linalg.norm(xy_neigh - xy_target[:, None, :], axis=-1)
    system = np.zeros((n, k + 1, k + 1))
    system[:, :k, :k] = (1 - nugget) * np.exp(-d_nn / range_km) + nugget * np.eye(k)[None]
    system[:, :k, k] = 1
    system[:, k, :k] = 1
    rhs = np.concatenate([(1 - nugget) * np.exp(-d_nt / range_km), np.ones((n, 1))], axis=1)
    weights = np.linalg.solve(system, rhs[..., None])[:, :k, 0]
    return np.clip((weights * indicators).sum(axis=1), 0, 1)


def day_features(data, xy, rain_params, ind_params, day, targets, network, exclude_self):
    """Features for targets from the network gauges on one day: amount, scale, and per-threshold indicators."""
    dist = data.distance_km[np.ix_(targets, network)].copy()
    if exclude_self:
        dist[network[None, :] == targets[:, None]] = np.inf
    k = min(K_NEIGHBOURS, len(network) - (1 if exclude_self else 0))
    order = np.argsort(dist, axis=1)[:, :k]
    values = data.rain[day, network][order]
    xy_neigh = xy[network][order]
    month = data.dates[day].month
    est, var = kriging_with_variance(xy_neigh, values, xy[targets], rain_params[month])
    out = {"est": np.clip(est, 0, None), "scale": np.sqrt(var) * (values.mean(axis=1) + 1.0)}
    season = "monsoon" if month in MONSOON else "other"
    for t in THRESHOLDS_MM:
        hit = (values >= t).astype(float)
        out[f"nearest_{t}"] = hit[:, 0]
        out[f"fraction_{t}"] = hit[:, :5].mean(axis=1)
        out[f"ik_{t}"] = indicator_kriging(xy_neigh, hit, xy[targets], *ind_params[t][season])
    return out


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def design(frame, t, with_indicator):
    columns = [np.log1p(frame["est"]), np.log(frame["scale"])]
    if with_indicator:
        columns.append(logit(frame[f"ik_{t}"]))
    return np.column_stack(columns)


def collect(data, xy, rain_params, ind_params, visible, day_list, targets_of_day, exclude_self):
    rows = []
    for day in day_list:
        network = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        if len(network) < 6:
            continue
        targets = targets_of_day(day, network)
        if len(targets) == 0:
            continue
        feats = day_features(data, xy, rain_params, ind_params, day, targets, network, exclude_self)
        feats.update({"day": day, "station": targets, "obs": data.rain[day, targets]})
        rows.append(pd.DataFrame(feats))
    return pd.concat(rows, ignore_index=True)


def run_fold(data, xy, fold):
    visible = data.visible_stations(fold)
    rain_params = fit_monthly_nested(data, visible)
    ind_params = {t: fit_indicator_correlograms(data, visible, t) for t in THRESHOLDS_MM}
    months = data.dates.month.to_numpy()
    # base rate per calendar month and threshold: visible gauges, training days
    base = {(m, t): np.nanmean(data.rain[np.ix_(data.is_train_day & (months == m), np.flatnonzero(visible))] >= t)
            for m in range(1, 13) for t in THRESHOLDS_MM}

    train_days = np.flatnonzero(data.is_train_day)
    train = collect(data, xy, rain_params, ind_params, visible, train_days,
                    lambda day, network: network, exclude_self=True)
    train = train[~np.isnan(train["obs"])]

    days, stations = test_targets(data, fold)
    test_frame = pd.DataFrame({"day": days, "station": stations})
    by_day = test_frame.groupby("day")["station"].apply(np.asarray)
    test = collect(data, xy, rain_params, ind_params, visible, by_day.index.to_numpy(),
                   lambda day, network: by_day[day], exclude_self=False)

    test["fold"] = fold
    test["month"] = months[test["day"]]
    train_season = season_of(months[train["day"]])
    test_season = season_of(test["month"].to_numpy())
    for t in THRESHOLDS_MM:
        test[f"base_{t}"] = [base[(m, t)] for m in test["month"]]
        y = (train["obs"] >= t).astype(int)
        for name, with_ind in [("amount_logistic", False), ("indicator_logistic", True)]:
            model = LogisticRegression(C=1.0, max_iter=1000).fit(design(train, t, with_ind), y)
            test[f"{name}_{t}"] = model.predict_proba(design(test, t, with_ind))[:, 1]
            # the same calibration fitted separately per season (monsoon, other)
            test[f"{name}_season_{t}"] = 0.0
            for season in ["monsoon", "other"]:
                fit_rows, apply_rows = train_season == season, test_season == season
                model = LogisticRegression(C=1.0, max_iter=1000).fit(design(train[fit_rows], t, with_ind),
                                                                      y[fit_rows])
                test.loc[apply_rows, f"{name}_season_{t}"] = model.predict_proba(
                    design(test[apply_rows], t, with_ind))[:, 1]
    ind_rows = [{"fold": fold, "threshold_mm": t, "season": s, "nugget": p[0], "range_km": p[1]}
                for t in THRESHOLDS_MM for s, p in ind_params[t].items()]
    return test, ind_rows


METHODS = ["nearest", "fraction", "amount_logistic", "amount_logistic_season", "ik", "indicator_logistic",
           "indicator_logistic_season"]


def brier(p, y):
    return np.mean((p - y) ** 2)


def score(table):
    out = []
    for t in THRESHOLDS_MM:
        y = (table["obs"] >= t).astype(float).to_numpy()
        for subset, mask in [("all", np.ones(len(table), bool)), ("monsoon", table["month"].isin(MONSOON).to_numpy())]:
            ref = brier(table.loc[mask, f"base_{t}"].to_numpy(), y[mask])
            for method in METHODS:
                p = table.loc[mask, f"{method}_{t}"].to_numpy()
                out.append({"threshold_mm": t, "subset": subset, "method": method, "events": int(y[mask].sum()),
                            "base_rate": y[mask].mean(), "mean_forecast": p.mean(),
                            "brier_skill": 1 - brier(p, y[mask]) / ref, "auc": roc_auc_score(y[mask], p)})
    return pd.DataFrame(out)


def bootstrap_difference(table, t, method, baseline, seed=0):
    """Paired day-block bootstrap of Brier(method) - Brier(baseline)."""
    y = (table["obs"] >= t).astype(float)
    diff = ((table[f"{method}_{t}"] - y) ** 2 - (table[f"{baseline}_{t}"] - y) ** 2)
    per_day = diff.groupby(table["day"]).agg(["sum", "count"])
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(per_day), size=(BOOTSTRAPS, len(per_day)))
    sums, counts = per_day["sum"].to_numpy()[picks].sum(axis=1), per_day["count"].to_numpy()[picks].sum(axis=1)
    samples = sums / counts
    return diff.mean(), *np.quantile(samples, [0.025, 0.975])


def main():
    variant = sys.argv[1] if len(sys.argv) > 1 else "main"
    out = RESULTS if variant == "main" else RESULTS / variant
    out.mkdir(parents=True, exist_ok=True)
    data = load_rain_data(variant)
    xy = projected_km(data.lat, data.lon)
    tables, ind_rows = [], []
    for fold in range(N_FOLDS):
        test, rows = run_fold(data, xy, fold)
        tables.append(test)
        ind_rows += rows
        print(f"fold {fold} done")
    table = pd.concat(tables, ignore_index=True)
    table = table[~np.isnan(table["obs"])]

    scores = score(table)
    scores.to_csv(out / "probability_scores.csv", index=False)
    ind = pd.DataFrame(ind_rows).groupby(["threshold_mm", "season"])[["nugget", "range_km"]].mean().reset_index()
    ind.to_csv(out / "indicator_correlograms.csv", index=False)

    boot = []
    for t in THRESHOLDS_MM:
        for method in ["ik", "indicator_logistic", "amount_logistic_season"]:
            mean, low, high = bootstrap_difference(table, t, method, "amount_logistic")
            boot.append({"threshold_mm": t, "method": method, "baseline": "amount_logistic",
                         "brier_difference": mean, "ci_low": low, "ci_high": high})
    pd.DataFrame(boot).to_csv(out / "brier_difference_intervals.csv", index=False)

    # reliability table for the 20 mm threshold
    rel = []
    for method in METHODS:
        p = table[f"{method}_20"]
        bins = pd.cut(p, [-0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 1.0]).rename("bin")
        g = pd.DataFrame({"p": p, "y": table["obs"] >= 20}).groupby(bins, observed=True)
        rel.append(g.agg(n=("p", "size"), mean_forecast=("p", "mean"), observed=("y", "mean"))
                   .reset_index().assign(method=method))
    pd.concat(rel).astype({"bin": str}).to_csv(out / "reliability_20mm.csv", index=False)

    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(scores.to_string(index=False))
        print(ind.to_string(index=False))
        print(pd.DataFrame(boot).to_string(index=False))


if __name__ == "__main__":
    main()
