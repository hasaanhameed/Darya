import pandas as pd

from app.forecast.dataset_freeze import freeze, read_frozen


def make_long() -> pd.DataFrame:
    return pd.DataFrame({
        "date": pd.to_datetime(["2024-08-01", "2024-08-02"]), "node_id": "tarbela", "variable": "outflow_cfs",
        "value": [250000.0, 260000.0], "unit": "cfs", "source": "wapda_hydel_synopsis",
        "available_at": pd.to_datetime(["2024-08-02 03:00", "2024-08-03 03:00"], utc=True),
        "ingested_at": pd.Timestamp("2026-10-18 13:59:34.639621", tz="UTC"),
        "quality_flag": "ok", "flags": ["", "date_typo"],
    })


def test_same_table_gives_same_hash(tmp_path):
    _, first = freeze(make_long(), tmp_path / "a")
    _, second = freeze(make_long(), tmp_path / "b")
    assert first == second


def test_changed_value_changes_the_hash(tmp_path):
    _, first = freeze(make_long(), tmp_path / "a")
    changed = make_long()
    changed.loc[0, "value"] = 1.0
    _, second = freeze(changed, tmp_path / "b")
    assert first != second


def test_frozen_table_reads_back_unchanged(tmp_path):
    path, _ = freeze(make_long(), tmp_path)
    pd.testing.assert_frame_equal(read_frozen(path), make_long(), check_dtype=False)
