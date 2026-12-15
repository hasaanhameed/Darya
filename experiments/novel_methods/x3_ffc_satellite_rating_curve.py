"""X3 rerun on the FFC nodes: Sentinel-1 water area as a flow gauge, with FFC measured flow as the truth.

X3 had measured flow (WAPDA outflow) for 7 reaches. FFC daily flows (main, 2026-12-15) give the flow entering
18 of the 20 reaches (all but those starting at Ghazi Barotha and Warsak, which FFC does not cover), in the
flood seasons that overlap Sentinel-1: Jul-Oct 2022 and 2023. The fits, scores and intervals are X3's own functions.
Flow is FFC outflow at the reach's upstream node (Nowshera: its single value). Zero-outflow days are dropped, as in X3.
Note: FFC's date at the WAPDA dams is one day after WAPDA's (ADR-052), so dates may be a day off the scene's.

Run from this folder: python x3_ffc_satellite_rating_curve.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual_sensors"))
from ffc_flow_data import load_ffc_tables  # noqa: E402
from x3_satellite_rating_curve import (REACHES, bootstrap_nse_gain, gauged, load_scenes, score,  # noqa: E402
                                       ungauged)

RESULTS = Path(__file__).parent / "results" / "x3_ffc"
EDGES = Path(__file__).resolve().parents[2] / "apps/backend/app/ingest/hydrorivers/reach_edges.csv"


def ffc_reaches(nodes: list[str]) -> dict[str, tuple[str, str]]:
    """reach -> (FFC node whose flow enters it, kind). Reaches X3 already had keep their label."""
    edges = pd.read_csv(EDGES)
    reaches = {}
    for edge in edges.itertuples():
        reach = f"{edge.upstream_node_id}_{edge.downstream_node_id}"
        if edge.upstream_node_id in nodes:
            kind = REACHES[reach][1] if reach in REACHES else "new with FFC"
            reaches[reach] = (edge.upstream_node_id, kind)
    return reaches


def build_table() -> pd.DataFrame:
    tables = load_ffc_tables()
    scenes = load_scenes()
    rows = []
    for reach, (node, kind) in ffc_reaches(list(tables["ffc_passing_cfs"].columns)).items():
        part = scenes[scenes["node_id"] == reach].set_index("date")
        rows.append(pd.DataFrame({
            "reach": reach, "kind": kind, "station": node,
            "area_km2": part["water_area_km2"],
            "flow_cfs": tables["ffc_passing_cfs"][node].reindex(part.index),
            "glofas_cfs": tables["glofas_cfs"][node].reindex(part.index),
            "area_median_km2": scenes.loc[scenes["node_id"] == reach, "water_area_km2"].median(),
            "glofas_median_cfs": tables["glofas_cfs"][node].median(),
        }).reset_index())
    table = pd.concat(rows, ignore_index=True).dropna(subset=["area_km2", "flow_cfs", "glofas_cfs"])
    table = table[(table["flow_cfs"] > 0) & (table["area_km2"] > 0)]
    table["year"] = table["date"].dt.year
    return table


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    table = ungauged(gauged(build_table()))
    scores = score(table)
    scores.to_csv(RESULTS / "scores_by_reach.csv", index=False)
    gains = pd.concat([bootstrap_nse_gain(table, "pred_area+glofas", "pred_glofas"),
                       bootstrap_nse_gain(table, "pred_area", "pred_glofas"),
                       bootstrap_nse_gain(table, "ungauged_area+glofas", "ungauged_glofas")])
    gains.to_csv(RESULTS / "nse_gain_intervals.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.2f}".format):
        print(f"{table['reach'].nunique()} reaches, {len(table)} scene-days, years {sorted(table['year'].unique())}")
        print(scores.to_string(index=False))
        print(gains.to_string(index=False))


if __name__ == "__main__":
    main()
