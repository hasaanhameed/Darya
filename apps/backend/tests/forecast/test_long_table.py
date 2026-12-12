import datetime as dt

import pandas as pd
import pytest

from app.forecast.long_table import add_available_at, build_long_table, wapda_to_long
from app.forecast.reference_tables import read_data_availability

INGESTED = pd.Timestamp("2026-10-18 13:59", tz="UTC")


def wapda_rows(flags: list[str]) -> pd.DataFrame:
    return pd.DataFrame({
        "node_id": ["tarbela"], "observed_on": [dt.date(2024, 8, 1)], "level_ft": [1500.0],
        "inflow_cfs": [300000.0], "outflow_total_cfs": [250000.0], "flags": [flags], "ingested_at": [INGESTED],
    })


def test_wapda_total_outflow_becomes_outflow_cfs():
    long = wapda_to_long(wapda_rows([]))
    assert set(long["variable"]) == {"level_ft", "inflow_cfs", "outflow_cfs"}
    assert long.loc[long["variable"] == "outflow_cfs", "value"].item() == 250000
    assert long.loc[long["variable"] == "level_ft", "unit"].item() == "ft"


def test_suspect_flag_excludes_only_its_own_field():
    long = wapda_to_long(wapda_rows(["suspect_inflow_cfs"])).set_index("variable")
    assert long.loc["inflow_cfs", "quality_flag"] == "exclude"
    assert long.loc["outflow_cfs", "quality_flag"] == "ok"


def test_repeated_previous_day_excludes_every_field():
    long = wapda_to_long(wapda_rows(["repeated_previous_day"]))
    assert (long["quality_flag"] == "exclude").all()


def test_note_flags_do_not_exclude():
    long = wapda_to_long(wapda_rows(["outflow_sum_mismatch", "date_typo"]))
    assert (long["quality_flag"] == "ok").all()


def test_available_at_adds_the_source_delay():
    long = add_available_at(wapda_to_long(wapda_rows([])), read_data_availability())
    assert (long["available_at"] == pd.Timestamp("2024-08-02 03:00", tz="UTC")).all()


def test_every_source_variable_has_an_availability_entry():
    glofas = pd.DataFrame({"node_id": ["guddu"], "observed_on": [dt.date(2024, 8, 1)], "discharge_m3s": [9000.0],
                           "flags": [[]], "ingested_at": [INGESTED]})
    imerg = pd.DataFrame({"node_id": ["guddu"], "observed_on": [dt.date(2024, 8, 1)],
                          "catchment_rainfall_mm": [3.0], "local_rainfall_mm": [5.0],
                          "flags": [[]], "ingested_at": [INGESTED]})
    long = build_long_table(wapda_rows([]), glofas, imerg, read_data_availability())
    assert long["available_at"].notna().all()
    assert len(long) == 6


def test_missing_availability_entry_is_an_error():
    with pytest.raises(ValueError):
        add_available_at(wapda_to_long(wapda_rows([])), read_data_availability().iloc[:1])


def test_sentinel1_keeps_the_pass_that_saw_most_of_the_reach_each_day():
    from app.forecast.long_table import sentinel1_to_long

    passes = pd.DataFrame({
        "reach_id": ["chashma_taunsa", "chashma_taunsa"],
        "acquired_at": [pd.Timestamp("2024-08-01 13:00", tz="UTC"), pd.Timestamp("2024-08-01 01:00", tz="UTC")],
        "covered_fraction": [0.4, 0.9], "water_area_km2": [10.0, 20.0], "flood_area_km2": [1.0, 2.0],
        "flags": [[], []], "ingested_at": [INGESTED, INGESTED],
    })
    long = sentinel1_to_long(passes).set_index("variable")
    assert long.loc["flood_area_km2", "value"] == 2.0
    assert long.loc["flood_area_km2", "unit"] == "km2"
    assert (long["date"] == pd.Timestamp("2024-08-01")).all()
