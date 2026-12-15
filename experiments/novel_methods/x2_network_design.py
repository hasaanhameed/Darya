"""X2: where should the next rain gauges go?

A design rule may only use locations and the correlogram, because a proposed site has no data yet.
Rules compared:
- random: add candidates in random order (10 seeds)
- farthest: the candidate farthest from every gauge already in the network
- max_variance: the candidate whose own kriging variance is highest (most uncertain spot)
- a_optimal: the candidate that most lowers the average kriging variance over a grid covering the network area

Test (no peeking): the 5 station folds are rotated. Base network = 3 folds, candidate sites = fold A,
evaluation gauges = fold B. Candidates are added k at a time by each rule; then nested kriging (X1b) estimates
the evaluation gauges' daily rain on test days (2010-2015) from base + added gauges. Lower RMSE at the evaluation
gauges means the rule picked more useful sites. Evaluation gauges cluster in cities, so a declustered RMSE is
also reported: each evaluation gauge's squared errors are weighted by 1 / (evaluation gauges within 50 km),
which approximates skill per unit area rather than per gauge.

Then the chosen rule is run on the full PMD network to suggest new sites and to rank existing gauges by how much
the network would lose without them.

Run from this folder: python x2_network_design.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import Delaunay

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import N_FOLDS, load_rain_data  # noqa: E402
from run_rain_classic import nearest_visible, projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, kriging, nested  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x2"
K_NEIGHBOURS = 15
ADD_STEPS = [0, 2, 4, 6, 8, 12, 16, 100]  # 100 = all candidates
RANDOM_SEEDS = 10
DESIGN_MONTHS = [7, 8]  # design for the monsoon: average the July and August correlograms
GRID_STEP_KM = 25.0
DECLUSTER_KM = 50.0


def design_params(params):
    return tuple(np.mean([params[m] for m in DESIGN_MONTHS], axis=0))


def covariance(xy_a, xy_b, p):
    d = np.linalg.norm(xy_a[:, None, :] - xy_b[None, :, :], axis=-1)
    return nested(d, *p)


def posterior_variance(xy_network, xy_targets, p):
    """Simple-kriging variance of a gauge reading at each target, given gauges at xy_network."""
    nugget = 1 - p[0] - p[2]
    c_nn = covariance(xy_network, xy_network, p) + nugget * np.eye(len(xy_network))
    c_nt = covariance(xy_network, xy_targets, p)
    solved = np.linalg.solve(c_nn, c_nt)
    return 1.0 - (c_nt * solved).sum(axis=0)


def region_grid(xy):
    """Grid points inside the convex hull of all gauges."""
    lo, hi = xy.min(axis=0), xy.max(axis=0)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], GRID_STEP_KM), np.arange(lo[1], hi[1], GRID_STEP_KM))
    grid = np.column_stack([gx.ravel(), gy.ravel()])
    return grid[Delaunay(xy).find_simplex(grid) >= 0]


def order_candidates(rule, xy, base, candidates, grid, p, seed=None):
    """Return candidate indices in the order the rule would add them."""
    chosen, remaining = [], list(candidates)
    if rule == "random":
        return list(np.random.default_rng(seed).permutation(candidates))
    while remaining:
        network = np.concatenate([base, chosen]).astype(int)
        if rule == "farthest":
            d = np.linalg.norm(xy[remaining][:, None, :] - xy[network][None, :, :], axis=-1).min(axis=1)
            best = int(np.argmax(d))
        elif rule == "max_variance":
            best = int(np.argmax(posterior_variance(xy[network], xy[remaining], p)))
        elif rule == "a_optimal":
            scores = [posterior_variance(xy[np.append(network, c)], grid, p).mean() for c in remaining]
            best = int(np.argmin(scores))
        else:
            raise ValueError(rule)
        chosen.append(remaining.pop(best))
    return chosen


def kriging_rmse(data, network_mask, eval_mask, params, xy, test_days, weights):
    """Nested kriging of every evaluation gauge reading on test days, from gauges in network_mask.
    Returns plain RMSE, declustered RMSE (weights per gauge) and the number of scored readings."""
    months = data.dates.month.to_numpy()
    sq_err, count, w_sq_err, w_count = 0.0, 0, 0.0, 0.0
    for day in test_days:
        reading = ~np.isnan(data.rain[day])
        targets = np.flatnonzero(eval_mask & reading)
        avail = np.flatnonzero(network_mask & reading)
        if len(targets) == 0 or len(avail) < 3:
            continue
        dist = data.distance_km[np.ix_(targets, avail)]
        order, _ = nearest_visible(dist, min(K_NEIGHBOURS, len(avail)))
        pred = kriging(xy[avail][order], data.rain[day, avail][order], xy[targets], params[months[day]])
        sq = (np.clip(pred, 0, None) - data.rain[day, targets]) ** 2
        sq_err += sq.sum()
        count += len(targets)
        w_sq_err += (weights[targets] * sq).sum()
        w_count += weights[targets].sum()
    return np.sqrt(sq_err / count), np.sqrt(w_sq_err / w_count), count


def evaluate_rules(data, xy, grid):
    test_days = np.flatnonzero(data.is_test_day)
    rows = []
    for rotation in range(N_FOLDS):
        fold_a, fold_b = rotation, (rotation + 1) % N_FOLDS
        base = np.flatnonzero((data.fold_of_station != fold_a) & (data.fold_of_station != fold_b))
        candidates = np.flatnonzero(data.fold_of_station == fold_a)
        eval_mask = data.fold_of_station == fold_b
        close = data.distance_km[np.ix_(eval_mask, eval_mask)] <= DECLUSTER_KM
        weights = np.zeros(len(xy))
        weights[eval_mask] = 1.0 / close.sum(axis=1)
        base_mask = np.zeros(len(xy), bool)
        base_mask[base] = True
        params = fit_monthly_nested(data, base_mask)  # correlogram from the base network only
        p = design_params(params)
        orders = {rule: order_candidates(rule, xy, base, candidates, grid, p)
                  for rule in ["farthest", "max_variance", "a_optimal"]}
        for seed in range(RANDOM_SEEDS):
            orders[f"random_{seed}"] = order_candidates("random", xy, base, candidates, grid, p, seed)
        for rule, order in orders.items():
            for k in ADD_STEPS:
                mask = base_mask.copy()
                mask[order[:k]] = True
                rmse, rmse_declustered, n = kriging_rmse(data, mask, eval_mask, params, xy, test_days, weights)
                rows.append({"rotation": rotation, "rule": rule, "added": min(k, len(order)), "rmse_mm": rmse,
                             "rmse_declustered_mm": rmse_declustered, "n": n,
                             "grid_variance": posterior_variance(xy[mask], grid, p).mean()})
        print(f"rotation {rotation} done", flush=True)
    return pd.DataFrame(rows)


def summarise(table, column="rmse_mm"):
    table = table.copy()
    table["rmse_mm"] = table[column]
    table["rule_group"] = table["rule"].str.replace(r"_\d+$", "", regex=True)
    table.loc[table["rule"].str.startswith("random"), "rule_group"] = "random"
    base = table[table["added"] == 0].groupby("rotation")["rmse_mm"].first()
    table["gain_mm"] = table["rotation"].map(base) - table["rmse_mm"]
    per_rotation = table.groupby(["rule_group", "added", "rotation"])["gain_mm"].mean().reset_index()
    return per_rotation.groupby(["rule_group", "added"])["gain_mm"].agg(["mean", "min", "max"]).reset_index()


def recommend(data, xy, grid, n_new=10):
    """Run the A-optimal rule on the full network: suggested new sites, and gauges the network can least lose."""
    all_mask = np.ones(len(xy), bool)
    p = design_params(fit_monthly_nested(data, all_mask))
    network = np.arange(len(xy))
    sites = []
    for _ in range(n_new):
        current = np.vstack([xy[network], np.array(sites).reshape(-1, 2)])
        scores = [posterior_variance(np.vstack([current, g]), grid, p).mean() for g in grid]
        sites.append(grid[int(np.argmin(scores))])
    base_variance = posterior_variance(xy, grid, p).mean()
    loss = [posterior_variance(np.delete(xy, i, axis=0), grid, p).mean() - base_variance for i in range(len(xy))]
    # projected km back to degrees (inverse of projected_km)
    site_table = pd.DataFrame(sites, columns=["x_km", "y_km"])
    site_table["lat"] = site_table["y_km"] / 110.57
    site_table["lon"] = site_table["x_km"] / (111.32 * np.cos(np.radians(30.0)))
    site_table["nearest_gauge_km"] = [np.linalg.norm(xy - s, axis=1).min() for s in sites]
    stations = pd.read_csv(Path("C:/Darya/data/derived/virtual_sensors/pmd_stations.csv")).set_index("id")
    value = pd.DataFrame({"station_id": data.station_ids, "variance_increase_if_removed": loss,
                          "name": stations.loc[data.station_ids, "name"].to_numpy()})
    return site_table, value.sort_values("variance_increase_if_removed"), base_variance


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = load_rain_data("allyears")
    xy = projected_km(data.lat, data.lon)
    grid = region_grid(xy)
    print(f"{len(grid)} grid points")
    table = evaluate_rules(data, xy, grid)
    table.to_csv(RESULTS / "rule_curves_raw.csv", index=False)
    summary = summarise(table)
    summary.to_csv(RESULTS / "rule_curves.csv", index=False)
    print(summary.round(3).to_string())
    declustered = summarise(table, "rmse_declustered_mm")
    declustered.to_csv(RESULTS / "rule_curves_declustered.csv", index=False)
    print(declustered.round(3).to_string())
    sites, value, base_variance = recommend(data, xy, grid)
    sites.to_csv(RESULTS / "suggested_sites.csv", index=False)
    value.to_csv(RESULTS / "gauge_value.csv", index=False)
    print(f"grid-mean kriging variance with today's network: {base_variance:.3f}")
    print(sites.round(2).to_string())
    print(value.head(10).to_string())
    print(value.tail(10).to_string())


if __name__ == "__main__":
    main()
