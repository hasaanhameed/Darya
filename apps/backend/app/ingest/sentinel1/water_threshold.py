"""Pick the radar brightness (VV, dB) below which a pixel counts as water (ADR-027)."""

import numpy as np
import pandas as pd

FALLBACK_THRESHOLD_DB = -16.0  # the dip between water and land in monsoon images (docs/DATA.md)
PLAUSIBLE_RANGE_DB = (-24.0, -13.0)  # Otsu results outside this split two kinds of land, not water from land
MIN_PIXELS = 1000  # fewer pixels than this give no reliable histogram


def otsu_threshold(histogram: pd.DataFrame) -> float:
    """Otsu's method: the split that best separates the histogram into two groups.

    `histogram` has lower_db (lower edge of each equal-width bucket) and count. Returns the edge
    between the two groups, in dB.
    """
    step_db = histogram["lower_db"].iloc[1] - histogram["lower_db"].iloc[0]
    centres = histogram["lower_db"].to_numpy() + step_db / 2
    counts = histogram["count"].to_numpy(dtype=float)

    pixels_below = np.cumsum(counts)
    pixels_above = counts.sum() - pixels_below
    with np.errstate(invalid="ignore", divide="ignore"):
        mean_below = np.cumsum(counts * centres) / pixels_below
        mean_above = ((counts * centres).sum() - np.cumsum(counts * centres)) / pixels_above
        between_group_variance = pixels_below * pixels_above * (mean_below - mean_above) ** 2
    best = int(np.nanargmax(between_group_variance[:-1]))
    return float(histogram["lower_db"].iloc[best + 1])


def choose_threshold(histogram: pd.DataFrame) -> tuple[float, bool]:
    """(threshold_db, used_fallback): Otsu when it gives a plausible water threshold, else −16 dB."""
    if histogram["count"].sum() < MIN_PIXELS:
        return FALLBACK_THRESHOLD_DB, True
    threshold_db = otsu_threshold(histogram)
    low, high = PLAUSIBLE_RANGE_DB
    if not low <= threshold_db <= high:
        return FALLBACK_THRESHOLD_DB, True
    return threshold_db, False
