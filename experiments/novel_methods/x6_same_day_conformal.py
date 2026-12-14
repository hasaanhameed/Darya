"""X6: honest ranges for a rain virtual gauge, calibrated on the same day's gauges.

Point estimate: ordinary nested kriging (X1b) from the visible gauges. The error scale of each estimate is
  scale = kriging standard deviation * (mean of the neighbours' rain that day + 1 mm)
so a wet, patchy day gets wider ranges than a dry one. The interval is
  [max(0, estimate - q * scale), estimate + q * scale].
Methods differ only in how q is chosen:
- gaussian: q = 1.28 (80%) or 1.64 (90%), as if errors were normal. No calibration.
- static_conformal: q = quantile of |error| / scale of leave-one-out estimates at visible gauges over all
  training days (1981-2009). One q for every day.
- same_day_conformal: q = the same quantile, but only over the visible gauges' leave-one-out errors on the
  same day. The visible gauges are observed that day, so this uses no future data and no hidden gauge.
  Days with fewer than MIN_CALIBRATION visible gauges fall back to static.
- same_day_week: same-day errors pooled with the visible gauges' errors over the previous 6 days (a week).
- static_mondrian / week_mondrian: as static_conformal / same_day_week, but with a separate q for each bin of
  the estimate (EST_BINS_MM). The bin depends only on the estimate, never on the outcome, so this is a valid
  conditional ("Mondrian") conformal method. It targets coverage on wet days, which the plain methods miss.

Scored on hidden gauges (5 station folds, test days 2010-2015): coverage (all, monsoon, rain >= 20 mm) and mean width.
Nominal 80% and 90%.

Run from this folder: python x6_same_day_conformal.py [variant]   (default main; seed1-seed4 for other folds)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import N_FOLDS, load_rain_data, test_targets  # noqa: E402
from run_rain_classic import projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, nested  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x6"
K_NEIGHBOURS = 15
LEVELS = [0.8, 0.9]
GAUSS_Q = {0.8: 1.2816, 0.9: 1.6449}
MIN_CALIBRATION = 10
WEEK_DAYS = 6
EST_BINS_MM = [0, 0.5, 2, 5, 10, 20, np.inf]


def kriging_with_variance(xy_neigh, values, xy_target, p):
    """Ordinary kriging of a gauge reading: estimate and variance (nugget included in the reading)."""
    n, k, _ = xy_neigh.shape
    nugget = 1 - p[0] - p[2]
    d_nn = np.linalg.norm(xy_neigh[:, :, None, :] - xy_neigh[:, None, :, :], axis=-1)
    d_nt = np.linalg.norm(xy_neigh - xy_target[:, None, :], axis=-1)
    system = np.zeros((n, k + 1, k + 1))
    system[:, :k, :k] = nested(d_nn, *p) + nugget * np.eye(k)[None]
    system[:, :k, k] = 1
    system[:, k, :k] = 1
    rhs = np.concatenate([nested(d_nt, *p), np.ones((n, 1))], axis=1)
    sol = np.linalg.solve(system, rhs[..., None])[..., 0]
    weights, lagrange = sol[:, :k], sol[:, k]
    estimate = (weights * values).sum(axis=1)
    variance = 1.0 - (weights * rhs[:, :k]).sum(axis=1) - lagrange
    return estimate, np.maximum(variance, 1e-6)


def estimate(data, xy, params, day, targets, network, exclude_self):
    """Estimate, scale and |error|/scale ingredients for targets from network gauges on one day."""
    month = data.dates[day].month
    dist = data.distance_km[np.ix_(targets, network)].copy()
    if exclude_self:
        dist[network[None, :] == targets[:, None]] = np.inf
    k = min(K_NEIGHBOURS, len(network) - (1 if exclude_self else 0))
    order = np.argsort(dist, axis=1)[:, :k]
    values = data.rain[day, network][order]
    est, var = kriging_with_variance(xy[network][order], values, xy[targets], params[month])
    est = np.clip(est, 0, None)
    scale = np.sqrt(var) * (values.mean(axis=1) + 1.0)
    return est, scale


def conformal_q(scores, level, fallback):
    """Finite-sample conformal quantile, or the fallback when there are too few scores."""
    if len(scores) < MIN_CALIBRATION:
        return fallback
    return np.quantile(scores, min(1.0, np.ceil((len(scores) + 1) * level) / len(scores)))


def run_fold(data, xy, fold):
    visible = data.visible_stations(fold)
    params = fit_monthly_nested(data, visible)
    days, stations = test_targets(data, fold)
    # 1) leave-one-out scores at visible gauges on every day (training days for static, test days for same-day)
    loo_scores, loo_bins = {}, {}
    for day in range(len(data.dates)):
        network = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        if len(network) < 5:
            continue
        est, scale = estimate(data, xy, params, day, network, network, exclude_self=True)
        loo_scores[day] = np.abs(data.rain[day, network] - est) / scale
        loo_bins[day] = np.digitize(est, EST_BINS_MM) - 1
    train_days = [d for d in loo_scores if data.is_train_day[d]]
    train_scores = np.concatenate([loo_scores[d] for d in train_days])
    train_bins = np.concatenate([loo_bins[d] for d in train_days])
    static_q = {lv: np.quantile(train_scores, lv) for lv in LEVELS}
    static_bin_q = {(b, lv): np.quantile(train_scores[train_bins == b], lv)
                    for b in range(len(EST_BINS_MM) - 1) for lv in LEVELS}
    # 2) hidden gauges on test days
    rows = []
    for day in np.unique(days):
        targets = stations[days == day]
        network = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        est, scale = estimate(data, xy, params, day, targets, network, exclude_self=False)
        same_day = loo_scores.get(day, np.array([]))
        week = np.concatenate([loo_scores.get(d, np.array([])) for d in range(day - WEEK_DAYS, day + 1)])
        week_bins = np.concatenate([loo_bins.get(d, np.array([], int)) for d in range(day - WEEK_DAYS, day + 1)])
        target_bins = np.digitize(est, EST_BINS_MM) - 1
        q = {}
        for lv in LEVELS:
            n_same = len(same_day)
            # finite-sample conformal quantile: ceil((n+1) * level) / n
            q[("gaussian", lv)] = GAUSS_Q[lv]
            q[("static_conformal", lv)] = static_q[lv]
            q[("same_day_conformal", lv)] = (np.quantile(same_day, min(1.0, np.ceil((n_same + 1) * lv) / n_same))
                                             if n_same >= MIN_CALIBRATION else static_q[lv])
            q[("same_day_week", lv)] = (np.quantile(week, min(1.0, np.ceil((len(week) + 1) * lv) / len(week)))
                                        if len(week) >= MIN_CALIBRATION else static_q[lv])
            q[("static_mondrian", lv)] = np.array([static_bin_q[(b, lv)] for b in target_bins])
            q[("week_mondrian", lv)] = np.array([conformal_q(week[week_bins == b], lv, static_bin_q[(b, lv)])
                                                 for b in target_bins])
        obs = data.rain[day, targets]
        for (method, lv), qv in q.items():
            lower, upper = np.maximum(0, est - qv * scale), est + qv * scale
            rows.append(pd.DataFrame({"fold": fold, "date": data.dates[day], "station": targets, "method": method,
                                      "level": lv, "obs": obs, "est": est, "lower": lower, "upper": upper}))
    return pd.concat(rows)


def summarise(table):
    table = table.assign(covered=(table["obs"] >= table["lower"]) & (table["obs"] <= table["upper"]),
                         width=table["upper"] - table["lower"],
                         monsoon=table["date"].dt.month.isin([6, 7, 8, 9]), heavy=table["obs"] >= 20,
                         wet=table["obs"] >= 1)
    out = []
    for (method, lv), g in table.groupby(["method", "level"]):
        out.append({"method": method, "level": lv, "coverage": g["covered"].mean(),
                    "coverage_wet": g.loc[g["wet"], "covered"].mean(),
                    "coverage_monsoon": g.loc[g["monsoon"], "covered"].mean(),
                    "coverage_heavy20": g.loc[g["heavy"], "covered"].mean(),
                    "mean_width_mm": g["width"].mean(), "mean_width_wet_mm": g.loc[g["wet"], "width"].mean(),
                    "coverage_by_year_min": g.groupby(g["date"].dt.year)["covered"].mean().min()})
    return pd.DataFrame(out)


def main():
    variant = sys.argv[1] if len(sys.argv) > 1 else "main"
    out = RESULTS if variant == "main" else RESULTS / variant
    out.mkdir(parents=True, exist_ok=True)
    data = load_rain_data(variant)
    xy = projected_km(data.lat, data.lon)
    table = pd.concat([run_fold(data, xy, fold) for fold in range(N_FOLDS)])
    summary = summarise(table)
    summary.to_csv(out / "interval_scores.csv", index=False)
    with pd.option_context("display.width", 250, "display.float_format", "{:.3f}".format):
        print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
