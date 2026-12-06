import pandas as pd
from shapely.geometry import box

from app.ingest.sentinel1.pass_grouper import group_passes, passes_over_strip


def scenes():
    """Rows shaped like earth_engine_reader.list_scenes: two slices of one pass, plus another pass."""
    return pd.DataFrame({
        "scene_id": ["S1A_slice_2", "S1A_slice_1", "S1C_other"],
        "platform": ["S1A", "S1A", "S1C"],
        "acquired_at": pd.to_datetime(["2022-08-25 01:17:07", "2022-08-25 01:16:42", "2022-08-25 13:20:14"], utc=True),
        "orbit_direction": ["DESCENDING", "DESCENDING", "ASCENDING"],
        "relative_orbit": [5, 5, 71],
        "footprint": [box(68, 26, 70, 28), box(68, 28, 70, 30), box(72, 26, 74, 28)],
    })


def test_slices_of_one_pass_become_one_pass():
    passes = group_passes(scenes()).set_index("pass_id")

    assert list(passes.index) == ["S1A_20220825_005", "S1C_20220825_071"]
    assert passes.loc["S1A_20220825_005", "scene_ids"] == ["S1A_slice_1", "S1A_slice_2"]


def test_a_pass_starts_at_its_first_slice_and_covers_all_slices():
    first_pass = group_passes(scenes()).set_index("pass_id").loc["S1A_20220825_005"]

    assert first_pass["acquired_at"] == pd.Timestamp("2022-08-25 01:16:42", tz="UTC")
    assert first_pass["footprint"].equals(box(68, 26, 70, 30))
    assert first_pass["orbit_direction"] == "DESCENDING"


def test_same_orbit_on_another_day_is_another_pass():
    later = scenes().iloc[[0]].assign(acquired_at=pd.Timestamp("2022-09-06 01:17:07", tz="UTC"))

    passes = group_passes(pd.concat([scenes(), later]))

    assert "S1A_20220906_005" in set(passes["pass_id"])


def test_keeps_only_passes_whose_footprint_touches_the_strip():
    strip = box(69, 29, 69.5, 29.5)

    over = passes_over_strip(group_passes(scenes()), strip)

    assert list(over["pass_id"]) == ["S1A_20220825_005"]
