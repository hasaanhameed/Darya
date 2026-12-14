"""X5: what did PMD's network expansion (about 50 new gauges from 2011) buy, and was it well placed?

Natural experiment. "Old" gauges report before 2010 and still report after mid-2012. "New" gauges start in 2011
or later. On every day from June 2012 to the end of the record, each old gauge's rain is estimated by nested
kriging (X1b), leaving the gauge itself out, from
  (a) the other old gauges only, and
  (b) the other old gauges plus every new gauge reporting that day.
The difference is the measured value of the expansion at the old sites.

Placement: with the monsoon design correlogram, the average kriging variance over a grid covering the network
is computed for the old network, the old plus the actual new gauges, and the old plus the same number of sites
chosen greedily by the A-optimal rule (X2). The share of the optimal variance reduction that the real expansion
achieved says how well the new gauges were placed for interpolation (PMD may of course have had other aims).

Run from this folder: python x5_network_expansion.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import load_rain_data  # noqa: E402
from run_rain_classic import projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, kriging, nested  # noqa: E402
from x2_network_design import design_params, posterior_variance, region_grid  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x5"
K_NEIGHBOURS = 15
EVAL_START = pd.Timestamp("2012-06-01")
MONSOON = [6, 7, 8, 9]


def station_groups(data):
    has = ~np.isnan(data.rain)
    first = np.array([data.dates[np.flatnonzero(has[:, s])[0]] for s in range(has.shape[1])])
    last = np.array([data.dates[np.flatnonzero(has[:, s])[-1]] for s in range(has.shape[1])])
    old = (first < pd.Timestamp("2010-01-01")) & (last >= EVAL_START)
    new = first >= pd.Timestamp("2011-01-01")
    return old, new


def leave_self_out_estimates(data, params, xy, targets_mask, network_mask, day_rows):
    """Nested-kriging estimate for each target gauge on each day, from network gauges other than itself."""
    months = data.dates.month.to_numpy()
    targets_all = np.flatnonzero(targets_mask)
    obs, est, days_out, station_out, nearest_km = [], [], [], [], []
    for day in day_rows:
        reading = ~np.isnan(data.rain[day])
        targets = targets_all[reading[targets_all]]
        avail = np.flatnonzero(network_mask & reading)
        if len(targets) == 0 or len(avail) < 4:
            continue
        dist = data.distance_km[np.ix_(targets, avail)].copy()
        dist[avail[None, :] == targets[:, None]] = np.inf  # never use the gauge itself
        order = np.argsort(dist, axis=1)[:, :min(K_NEIGHBOURS, len(avail) - 1)]
        values = data.rain[day, avail]
        pred = kriging(xy[avail][order], values[order], xy[targets], params[months[day]])
        obs.append(data.rain[day, targets])
        est.append(np.clip(pred, 0, None))
        days_out.append(np.full(len(targets), day))
        station_out.append(targets)
        nearest_km.append(np.take_along_axis(dist, order[:, :1], axis=1)[:, 0])
    return pd.DataFrame({"day": np.concatenate(days_out), "station": np.concatenate(station_out),
                         "obs": np.concatenate(obs), "est": np.concatenate(est),
                         "nearest_km": np.concatenate(nearest_km)})


def greedy_a_optimal(xy_network, grid, p, n_add):
    """Greedy A-optimal sites from the grid, with exact rank-one updates of the posterior covariance of
    gauge readings at grid points. Returns chosen grid indices and the grid-mean variance after each addition."""
    nugget = 1 - p[0] - p[2]
    d_gg = np.linalg.norm(grid[:, None, :] - grid[None, :, :], axis=-1)
    prior = nested(d_gg, *p) + nugget * np.eye(len(grid))
    c_ng = nested(np.linalg.norm(xy_network[:, None, :] - grid[None, :, :], axis=-1), *p)
    c_nn = nested(np.linalg.norm(xy_network[:, None, :] - xy_network[None, :, :], axis=-1), *p) + nugget * np.eye(len(xy_network))
    sigma = prior - c_ng.T @ np.linalg.solve(c_nn, c_ng)
    chosen, curve = [], [np.diag(sigma).mean()]
    for _ in range(n_add):
        with np.errstate(divide="ignore", invalid="ignore"):  # chosen sites have zero variance left
            reduction = (sigma ** 2).sum(axis=0) / np.diag(sigma)
        reduction[chosen] = -np.inf
        best = int(np.argmax(reduction))
        sigma = sigma - np.outer(sigma[:, best], sigma[best, :]) / sigma[best, best]
        chosen.append(best)
        curve.append(np.diag(sigma).mean())
    return chosen, curve


def score(frame):
    err = frame["est"] - frame["obs"]
    return {"n": len(frame), "rmse_mm": np.sqrt((err ** 2).mean()), "r": np.corrcoef(frame["obs"], frame["est"])[0, 1],
            "heavy20_hit_rate": ((frame["est"] >= 20) & (frame["obs"] >= 20)).sum() / max((frame["obs"] >= 20).sum(), 1),
            "mean_nearest_km": frame["nearest_km"].mean()}


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = load_rain_data("allyears")
    xy = projected_km(data.lat, data.lon)
    old, new = station_groups(data)
    print(f"old gauges: {old.sum()}, new gauges: {new.sum()}")
    params = fit_monthly_nested(data, old)  # correlogram from the old network, the same for both arms
    day_rows = np.flatnonzero(data.dates >= EVAL_START)

    arms = {"old_only": old, "old_plus_new": old | new}
    frames = {name: leave_self_out_estimates(data, params, xy, old, mask, day_rows) for name, mask in arms.items()}
    merged = frames["old_only"].merge(frames["old_plus_new"], on=["day", "station", "obs"], suffixes=("_old", "_all"))
    rows = []
    monsoon = np.isin(data.dates.month.to_numpy()[merged["day"]], MONSOON)
    for period, mask in {"all days": np.ones(len(merged), bool), "monsoon": monsoon}.items():
        for arm, suffix in [("old_only", "_old"), ("old_plus_new", "_all")]:
            part = merged.loc[mask, ["obs", f"est{suffix}", f"nearest_km{suffix}"]]
            part.columns = ["obs", "est", "nearest_km"]
            rows.append({"period": period, "arm": arm, **score(part)})
    skill = pd.DataFrame(rows)
    skill.to_csv(RESULTS / "expansion_skill.csv", index=False)
    print(skill.round(3).to_string(index=False))

    # bootstrap the RMSE gain over days
    sq = merged.assign(sq_old=(merged["est_old"] - merged["obs"]) ** 2, sq_all=(merged["est_all"] - merged["obs"]) ** 2)
    per_day = sq.groupby("day")[["sq_old", "sq_all"]].agg(["sum", "size"])
    rng = np.random.default_rng(0)
    gains = []
    for _ in range(1000):
        pick = rng.integers(0, len(per_day), len(per_day))
        n = per_day[("sq_old", "size")].to_numpy()[pick].sum()
        gains.append(np.sqrt(per_day[("sq_old", "sum")].to_numpy()[pick].sum() / n)
                     - np.sqrt(per_day[("sq_all", "sum")].to_numpy()[pick].sum() / n))
    print(f"RMSE gain from expansion: {np.mean(gains):.3f} mm (95% {np.quantile(gains, 0.025):.3f} to {np.quantile(gains, 0.975):.3f})")

    # gain by station, against how much closer the nearest neighbour became
    by_station = merged.groupby("station").apply(lambda g: pd.Series({
        "rmse_old": np.sqrt(((g["est_old"] - g["obs"]) ** 2).mean()), "rmse_all": np.sqrt(((g["est_all"] - g["obs"]) ** 2).mean()),
        "nearest_old_km": g["nearest_km_old"].mean(), "nearest_all_km": g["nearest_km_all"].mean()}), include_groups=False)
    by_station["gain_mm"] = by_station["rmse_old"] - by_station["rmse_all"]
    by_station.index = data.station_ids[by_station.index]
    by_station.to_csv(RESULTS / "expansion_gain_by_station.csv")
    closer = by_station["nearest_old_km"] - by_station["nearest_all_km"] > 10
    print(f"stations whose nearest neighbour got >10 km closer: {closer.sum()}, median gain "
          f"{by_station.loc[closer, 'gain_mm'].median():.3f} mm; others median gain {by_station.loc[~closer, 'gain_mm'].median():.3f} mm")

    # placement efficiency
    grid = region_grid(xy[old | new])
    p = design_params(params)
    v_old = posterior_variance(xy[old], grid, p).mean()
    v_actual = posterior_variance(xy[old | new], grid, p).mean()
    chosen, curve = greedy_a_optimal(xy[old], grid, p, int(new.sum()))
    v_opt = curve[-1]
    n_match = int(np.argmax(np.array(curve) <= v_actual)) if (np.array(curve) <= v_actual).any() else None
    placement = {"old_gauges": int(old.sum()), "new_gauges": int(new.sum()), "grid_points": len(grid),
                 "variance_old": v_old, "variance_old_plus_actual": v_actual, "variance_old_plus_optimal": v_opt,
                 "share_of_optimal_reduction": (v_old - v_actual) / (v_old - v_opt),
                 "optimal_sites_needed_to_match_actual": n_match}
    pd.Series(placement).to_csv(RESULTS / "placement_efficiency.csv", header=["value"])
    pd.DataFrame({"added": np.arange(len(curve)), "grid_mean_variance": curve}).to_csv(RESULTS / "optimal_curve.csv", index=False)
    print(pd.Series(placement).to_string())


if __name__ == "__main__":
    main()
