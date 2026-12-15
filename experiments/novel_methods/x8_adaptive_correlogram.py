"""X8: pick the correlogram per month from the visible gauges alone (single exponential or nested).

X1b's nested correlogram beats ordinary kriging on dense networks but loses on the half-density network
(thin50), where too few close gauge pairs exist to fit its short scale. A deployed virtual gauge cannot know in
advance which case it is in. Here each fold and calendar month chooses between the two correlograms by
leave-one-out RMSE at the visible gauges on training days (every SUBSAMPLE-th day, for speed). Hidden gauges
are never used for the choice.

Saved as model `kriging_auto`. Compare with kriging_ok and kriging_nested on the same variant via compare_rain.py.
Run from this folder: python x8_adaptive_correlogram.py <variant> [<variant> ...]
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import N_FOLDS, load_rain_data, save_predictions, test_targets  # noqa: E402
from run_rain_classic import fit_monthly_correlograms, ordinary_kriging, projected_km  # noqa: E402
from x1b_nested_kriging import fit_monthly_nested, kriging  # noqa: E402

MODEL_NAME = "kriging_auto"
K_NEIGHBOURS = 15
SUBSAMPLE = 3
RESULTS = Path(__file__).parent / "results" / "x8"


def both_estimates(data, xy, day, targets, network, single, nested_p, exclude_self):
    dist = data.distance_km[np.ix_(targets, network)].copy()
    if exclude_self:
        dist[network[None, :] == targets[:, None]] = np.inf
    k = min(K_NEIGHBOURS, len(network) - (1 if exclude_self else 0))
    order = np.argsort(dist, axis=1)[:, :k]
    values = data.rain[day, network][order]
    xy_neigh = xy[network][order]
    return (ordinary_kriging(xy_neigh, values, xy[targets], *single),
            kriging(xy_neigh, values, xy[targets], nested_p))


def choose_per_month(data, xy, visible, single, nested_p):
    """Leave-one-out squared errors at visible gauges, per calendar month, for both correlograms."""
    months = data.dates.month.to_numpy()
    sums = {m: np.zeros(3) for m in range(1, 13)}  # single, nested, count
    for day in np.flatnonzero(data.is_train_day)[::SUBSAMPLE]:
        network = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        if len(network) < 6:
            continue
        m = months[day]
        est_single, est_nested = both_estimates(data, xy, day, network, network, single[m], nested_p[m], True)
        obs = data.rain[day, network]
        sums[m] += [((est_single - obs) ** 2).sum(), ((est_nested - obs) ** 2).sum(), len(obs)]
    return {m: {"loo_rmse_single": np.sqrt(s[0] / s[2]), "loo_rmse_nested": np.sqrt(s[1] / s[2]),
                "choice": "nested" if s[1] < s[0] else "single"} for m, s in sums.items()}


def run_fold(data, xy, fold):
    visible = data.visible_stations(fold)
    single, nested_p = fit_monthly_correlograms(data, visible), fit_monthly_nested(data, visible)
    choice = choose_per_month(data, xy, visible, single, nested_p)
    days, stations = test_targets(data, fold)
    months = data.dates.month.to_numpy()
    pred = np.zeros(len(days))
    for day in np.unique(days):
        rows = np.flatnonzero(days == day)
        network = np.flatnonzero(visible & ~np.isnan(data.rain[day]))
        m = months[day]
        est_single, est_nested = both_estimates(data, xy, day, stations[rows], network, single[m], nested_p[m],
                                                False)
        pred[rows] = est_nested if choice[m]["choice"] == "nested" else est_single
    save_predictions(data, MODEL_NAME, fold, days, stations, pred)
    return [{"fold": fold, "month": m, **c} for m, c in choice.items()]


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    for variant in sys.argv[1:] or ["main"]:
        data = load_rain_data(variant)
        xy = projected_km(data.lat, data.lon)
        rows = []
        for fold in range(N_FOLDS):
            rows += run_fold(data, xy, fold)
        table = pd.DataFrame(rows).assign(variant=variant)
        table.to_csv(RESULTS / f"choices_{variant}.csv", index=False)
        print(variant, "months choosing nested:", (table["choice"] == "nested").sum(), "of", len(table))


if __name__ == "__main__":
    main()
