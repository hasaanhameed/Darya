"""Leaves out the one row the 2022 FFC flood report copied by mistake (issue #13, ADR-057).

On page 161, the 31 August row repeats the 1 August row at four stations, in the middle of the flood peak. The database
keeps the row as printed. Delete this module once the loader flags the row and the forecasts have been rebuilt.
"""

import datetime as dt

import pandas as pd

COPIED_DAY = dt.date(2022, 8, 31)
COPIED_NODES = ["taunsa", "guddu", "sukkur", "kotri"]


def without_copied_readings(readings: pd.DataFrame) -> pd.DataFrame:
    copied = (readings.observed_on == COPIED_DAY) & readings.node_id.isin(COPIED_NODES)
    return readings[~copied].reset_index(drop=True)


def without_forecasts_from_copied_readings(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Drops the forecasts whose last known reading is a copied one: those issued the next morning."""
    issued = COPIED_DAY + dt.timedelta(days=1)
    return forecasts[~((forecasts.issued_on == issued) & forecasts.node_id.isin(COPIED_NODES))].reset_index(drop=True)


def without_estimates_from_copied_readings(estimates: pd.DataFrame) -> pd.DataFrame:
    """Drops the copied day for every switched-off gauge, because each estimate reads the other copied stations."""
    return estimates[estimates.observed_on != COPIED_DAY].reset_index(drop=True)
