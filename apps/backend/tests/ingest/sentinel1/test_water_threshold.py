import numpy as np
import pandas as pd
import pytest

from app.ingest.sentinel1.water_threshold import FALLBACK_THRESHOLD_DB, choose_threshold, otsu_threshold

STEP_DB = 0.25


def histogram(peaks: list[tuple[float, float, float]]) -> pd.DataFrame:
    """A smooth histogram of VV (dB) with Gaussian peaks given as (centre_db, width_db, pixels)."""
    lower_db = np.arange(-35, 10, STEP_DB)
    centres = lower_db + STEP_DB / 2
    counts = sum(pixels * np.exp(-0.5 * ((centres - centre) / width) ** 2) for centre, width, pixels in peaks)
    return pd.DataFrame({"lower_db": lower_db, "count": counts})


def test_otsu_splits_water_from_land_between_the_two_peaks():
    water_and_land = histogram([(-24, 1.5, 3000), (-10, 2.0, 10000)])

    assert -21 < otsu_threshold(water_and_land) < -14


def test_uses_otsu_when_it_lands_in_the_plausible_range():
    threshold_db, used_fallback = choose_threshold(histogram([(-24, 1.5, 3000), (-10, 2.0, 10000)]))

    assert -21 < threshold_db < -14
    assert used_fallback is False


def test_accepts_a_monsoon_threshold_just_below_minus_13_db():
    # rough, muddy flood water is brighter on radar than calm water, so the split sits higher
    threshold_db, used_fallback = choose_threshold(histogram([(-18, 3.0, 3000), (-8, 1.0, 10000)]))

    assert threshold_db == -13.25
    assert used_fallback is False


def test_fallback_is_minus_16_db():
    assert FALLBACK_THRESHOLD_DB == -16.0


def test_falls_back_when_otsu_splits_two_kinds_of_land():
    # no water: Otsu splits fields from towns, around -6 dB, which is not a water threshold
    threshold_db, used_fallback = choose_threshold(histogram([(-12, 1.5, 10000), (0, 1.5, 3000)]))

    assert threshold_db == FALLBACK_THRESHOLD_DB
    assert used_fallback is True


def test_falls_back_when_there_are_almost_no_pixels():
    empty = histogram([(-10, 2.0, 0.0)])

    assert choose_threshold(empty) == (FALLBACK_THRESHOLD_DB, True)
