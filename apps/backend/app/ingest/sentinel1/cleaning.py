"""Turn measured passes into sentinel1_reach_water rows: areas in km², coverage and quality flags."""

import numpy as np
import pandas as pd

METHOD_VERSION = "edge_otsu_v1"  # VV dB, 3×3 median, 40 m, Otsu near the river edge, −16 dB fallback (ADR-027)
MIN_COVERAGE = 0.9  # flag a pass that sees less than 90% of the strip
M2_PER_KM2 = 1e6

OUTPUT_COLUMNS = [
    "reach_id", "pass_id", "acquired_at", "scene_ids", "covered_fraction", "valid_area_km2",
    "water_area_km2", "permanent_water_km2", "flood_area_km2", "threshold_db", "method_version", "flags",
]


def build_water_rows(measured: pd.DataFrame) -> pd.DataFrame:
    """One row per reach and pass. Values are kept as measured; problems only add flags.

    `measured` has reach_id, pass_id, acquired_at, scene_ids, strip_area_km2, threshold_db,
    threshold_fallback, and the Earth Engine areas valid_m2, water_m2, permanent_m2 and flood_m2.
    Flags: `no_valid_pixels` (the pass has no data over the strip), `partial_coverage` (it sees under
    90% of the strip), `threshold_fallback` (Otsu was implausible, so −16 dB was used).
    """
    no_valid_pixels = measured["valid_m2"] <= 0
    rows = measured.assign(
        valid_area_km2=measured["valid_m2"] / M2_PER_KM2,
        water_area_km2=measured["water_m2"] / M2_PER_KM2,
        permanent_water_km2=measured["permanent_m2"] / M2_PER_KM2,
        flood_area_km2=measured["flood_m2"] / M2_PER_KM2,
        covered_fraction=(measured["valid_m2"] / M2_PER_KM2 / measured["strip_area_km2"]).clip(upper=1.0),
        threshold_db=measured["threshold_db"].where(~no_valid_pixels, np.nan),
        method_version=METHOD_VERSION,
    )
    checks = pd.DataFrame({
        "no_valid_pixels": no_valid_pixels,
        "partial_coverage": ~no_valid_pixels & (rows["covered_fraction"] < MIN_COVERAGE),
        "threshold_fallback": ~no_valid_pixels & measured["threshold_fallback"],
    }, index=rows.index)
    flags = checks.apply(lambda row: [name for name in checks.columns if row[name]], axis=1, result_type="reduce")
    return rows.assign(flags=flags)[OUTPUT_COLUMNS].reset_index(drop=True)
