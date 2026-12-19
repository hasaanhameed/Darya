"""Fixtures for the forecast tests: small synthetic as-of views for the E7 tests (no database, no real data)."""

import numpy as np
import pandas as pd
import pytest

from app.forecast.panel import AsOfView, minimum_lags_by_variable
from app.forecast.sequence_data import NODE_IDS

MEASURED = ["tarbela", "ghazi_barotha", "warsak", "jinnah", "chashma", "mangla"]
DAYS = pd.date_range("2022-01-01", "2025-12-31")


def synthetic_views(seed: int = 0, rewrite_from: pd.Timestamp | None = None) -> dict[str, AsOfView]:
    """Random but smooth flows. `rewrite_from` replaces every measured flow and level from that day on."""
    generator = np.random.default_rng(seed)
    lags = minimum_lags_by_variable()
    views = {}
    seasonal = 1 + 0.5 * np.sin(2 * np.pi * DAYS.dayofyear / 365.25)
    for variable in ("outflow_cfs", "inflow_cfs", "level_ft", "catchment_rainfall_mm", "discharge_m3s"):
        columns = MEASURED if variable in ("outflow_cfs", "inflow_cfs", "level_ft") else NODE_IDS
        noise = generator.normal(0, 0.1, (len(DAYS), len(columns))).cumsum(axis=0) * 0.05
        values = pd.DataFrame(1000 * seasonal.to_numpy()[:, None] * np.exp(noise), index=DAYS, columns=columns)
        if rewrite_from is not None and variable in ("outflow_cfs", "inflow_cfs", "level_ft"):
            rewritten = np.random.default_rng(99).uniform(1, 5000, values.loc[rewrite_from:].shape)
            values.loc[rewrite_from:] = rewritten
        views[variable] = AsOfView(values, lags[variable])
    return views


@pytest.fixture
def make_views():
    return synthetic_views


@pytest.fixture
def days():
    return DAYS
