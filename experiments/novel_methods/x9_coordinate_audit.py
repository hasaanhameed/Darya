"""X9: is each PMD rain gauge where its listed coordinates say? (a coordinate audit from the rain itself)

docs/DATA.md notes the PMD station coordinates are approximate. A gauge's rain correlates with its neighbours'
in a way that falls off with distance. So the correlations themselves say roughly where a gauge is. For each
gauge we search a grid around its listed position for the point whose distances best explain its observed
correlations, under one correlation-distance curve fitted to all gauges.

Rain also varies with terrain and wind, so the best point is never exactly the listed point. Two checks
separate a real coordinate error from that noise:
1. Split halves: correlations from odd years and from even years each give a best point. A real error moves both
   halves to the same place; noise does not. A gauge is flagged when both halves move more than FLAG_KM and land
   within AGREE_KM of each other, and the fit improves in both.
2. Recovery test: shift every gauge's listed position by SHIFT_KM in a random direction and check how often the
   search finds its way back (within AGREE_KM). This shows what size of error the method can see.

Monsoon days (Jun-Sep), all years 1981-2015. Distances on the same flat projection as the kriging (km).
Run from this folder: python x9_coordinate_audit.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from rain_data import load_rain_data  # noqa: E402
from run_rain_classic import projected_km  # noqa: E402
from x1b_nested_kriging import nested  # noqa: E402

RESULTS = Path(__file__).parent / "results" / "x9"
MONSOON = [6, 7, 8, 9]
MIN_OVERLAP_DAYS = 150
MAX_PAIR_KM = 400  # only gauges within this listed distance inform a gauge's position
SEARCH_KM, STEP_KM = 150, 5
FLAG_KM, AGREE_KM = 25, 20
SHIFT_KM = 40
SEED = 0


def correlations(rain):
    return pd.DataFrame(rain).corr(min_periods=MIN_OVERLAP_DAYS).to_numpy()


def fit_curve(corr, dist):
    upper = np.triu_indices(len(dist), k=1)
    c, d = corr[upper], dist[upper]
    ok = ~np.isnan(c) & (d < MAX_PAIR_KM)
    p, _ = curve_fit(nested, d[ok], c[ok], p0=[0.3, 10, 0.5, 300], bounds=([0, 1, 0, 50], [1, 50, 1, 5000]))
    return p


def best_position(s, start_xy, xy, corr, p, partners):
    """Grid point around start_xy whose distances best explain gauge s's correlations with its partners."""
    offsets = np.arange(-SEARCH_KM, SEARCH_KM + STEP_KM, STEP_KM)
    grid = start_xy + np.stack(np.meshgrid(offsets, offsets), axis=-1).reshape(-1, 2)
    observed = corr[s, partners]
    dist = np.linalg.norm(grid[:, None, :] - xy[partners][None, :, :], axis=-1)
    loss = ((nested(dist, *p) - observed[None, :]) ** 2).mean(axis=1)
    listed = ((nested(np.linalg.norm(xy[partners] - start_xy, axis=1), *p) - observed) ** 2).mean()
    return grid[np.argmin(loss)], loss.min(), listed


def partners_of(s, xy_listed, corr):
    d = np.linalg.norm(xy_listed - xy_listed[s], axis=1)
    return np.flatnonzero((d < MAX_PAIR_KM) & (np.arange(len(d)) != s) & ~np.isnan(corr[s]))


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = load_rain_data("allyears")
    xy = projected_km(data.lat, data.lon)
    dist = np.linalg.norm(xy[:, None] - xy[None], axis=-1)
    monsoon = np.asarray(data.dates.month.isin(MONSOON))
    years = np.asarray(data.dates.year)
    corr_all = correlations(data.rain[monsoon])
    halves = {"odd": correlations(data.rain[monsoon & (years % 2 == 1)]),
              "even": correlations(data.rain[monsoon & (years % 2 == 0)])}
    p_all = fit_curve(corr_all, dist)
    p_half = {h: fit_curve(c, dist) for h, c in halves.items()}
    print("curve (c_short, l_short, c_long, l_long):", np.round(p_all, 3))

    rows = []
    for s in range(len(xy)):
        partners = partners_of(s, xy, corr_all)
        if len(partners) < 5:
            continue
        row = {"station_id": data.station_ids[s], "lat": data.lat[s], "lon": data.lon[s], "partners": len(partners)}
        best, loss_best, loss_listed = best_position(s, xy[s], xy, corr_all, p_all, partners)
        row.update({"shift_km": np.linalg.norm(best - xy[s]), "shift_east_km": best[0] - xy[s][0],
                    "shift_north_km": best[1] - xy[s][1], "loss_ratio": loss_best / loss_listed})
        half_best = {}
        for h, corr in halves.items():
            ph = partners_of(s, xy, corr)
            if len(ph) < 5:
                break
            b, lb, ll = best_position(s, xy[s], xy, corr, p_half[h], ph)
            half_best[h] = b
            row[f"shift_{h}_km"], row[f"loss_ratio_{h}"] = np.linalg.norm(b - xy[s]), lb / ll
        if len(half_best) == 2:
            row["halves_apart_km"] = np.linalg.norm(half_best["odd"] - half_best["even"])
            row["flagged"] = bool(min(row["shift_odd_km"], row["shift_even_km"]) > FLAG_KM
                                  and row["halves_apart_km"] < AGREE_KM
                                  and max(row["loss_ratio_odd"], row["loss_ratio_even"]) < 0.9)
        rows.append(row)
    audit = pd.DataFrame(rows)
    audit.to_csv(RESULTS / "coordinate_audit.csv", index=False)

    # recovery test: move each gauge's listed position, search from there, see if we get back
    rng = np.random.default_rng(SEED)
    rec = []
    for s in range(len(xy)):
        angle = rng.uniform(0, 2 * np.pi)
        moved = xy[s] + SHIFT_KM * np.array([np.cos(angle), np.sin(angle)])
        partners = partners_of(s, xy, corr_all)
        if len(partners) < 5:
            continue
        best, _, _ = best_position(s, moved, xy, corr_all, p_all, partners)
        rec.append({"station_id": data.station_ids[s], "error_after_km": np.linalg.norm(best - xy[s]),
                    "recovered": np.linalg.norm(best - xy[s]) < AGREE_KM})
    recovery = pd.DataFrame(rec)
    recovery.to_csv(RESULTS / "recovery_test.csv", index=False)

    with pd.option_context("display.width", 200, "display.float_format", "{:.2f}".format):
        print("listed positions: median best-fit shift km", audit["shift_km"].median().round(1),
              "| halves agree (<20 km apart):", (audit["halves_apart_km"] < AGREE_KM).mean().round(2))
        print(f"recovery of a {SHIFT_KM} km shift: {recovery['recovered'].mean():.2f}",
              f"(median error after search {recovery['error_after_km'].median():.1f} km)")
        print(audit[audit["flagged"] == True].to_string(index=False))  # noqa: E712


if __name__ == "__main__":
    main()
