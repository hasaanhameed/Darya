import pandas as pd
import pytest

from app.ingest.sentinel1.cleaning import METHOD_VERSION, build_water_rows


def measured(**overrides) -> pd.DataFrame:
    """One pass over one reach, as the ingest script gathers it (areas in m², from Earth Engine)."""
    values = {
        "reach_id": "taunsa_guddu", "pass_id": "S1A_20220825_005",
        "acquired_at": pd.Timestamp("2022-08-25 01:16:42", tz="UTC"), "scene_ids": [["S1A_slice_1"]],
        "strip_area_km2": 1000.0, "threshold_db": -18.5, "threshold_fallback": False,
        "valid_m2": 950e6, "water_m2": 300e6, "permanent_m2": 50e6, "flood_m2": 260e6,
    }
    values.update(overrides)
    return pd.DataFrame(values)


def test_converts_areas_to_km2_and_coverage_to_a_fraction():
    row = build_water_rows(measured()).iloc[0]

    assert row["valid_area_km2"] == 950.0
    assert row["water_area_km2"] == 300.0
    assert row["permanent_water_km2"] == 50.0
    assert row["flood_area_km2"] == 260.0
    assert row["covered_fraction"] == pytest.approx(0.95)
    assert row["method_version"] == METHOD_VERSION
    assert row["flags"] == []


def test_flags_partial_coverage():
    row = build_water_rows(measured(valid_m2=400e6)).iloc[0]

    assert row["flags"] == ["partial_coverage"]


def test_flags_threshold_fallback():
    row = build_water_rows(measured(threshold_fallback=True)).iloc[0]

    assert "threshold_fallback" in row["flags"]


def test_a_pass_with_no_valid_pixels_keeps_its_row_without_a_threshold():
    row = build_water_rows(measured(valid_m2=0.0, water_m2=0.0, permanent_m2=0.0, flood_m2=0.0,
                                    threshold_fallback=True)).iloc[0]

    assert row["flags"] == ["no_valid_pixels"]
    assert pd.isna(row["threshold_db"])
    assert row["covered_fraction"] == 0.0


def test_output_has_exactly_the_table_columns():
    assert list(build_water_rows(measured()).columns) == [
        "reach_id", "pass_id", "acquired_at", "scene_ids", "covered_fraction", "valid_area_km2",
        "water_area_km2", "permanent_water_km2", "flood_area_km2", "threshold_db", "method_version", "flags",
    ]
