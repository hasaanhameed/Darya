"""Paired persistence-NSE differences between two forecast tables on identical rows, with block-bootstrap intervals."""

import pandas as pd

from app.forecast import metrics
from app.forecast.preregistered_bar import in_window

MIN_ROWS = 20


def paired_differences(frames: dict[str, pd.DataFrame], variant: str, windows: list[str], block_days: int, resamples: int,
                       reference: str = "baseline") -> pd.DataFrame:
    """Persistence-NSE of `variant` minus `reference`, per series, lead, test year and window (by target day)."""
    rows = []
    for window in windows:
        chosen = frames[variant][in_window(frames[variant]["date"], window)]
        compared = frames[reference][in_window(frames[reference]["date"], window)]
        for (series, lead, year), block in chosen.groupby(["series", "lead", "fold_year"]):
            other = compared[(compared["series"] == series) & (compared["lead"] == lead) & (compared["fold_year"] == year)]
            if len(block) < MIN_ROWS or len(other) < MIN_ROWS:
                continue
            estimate, low, high = metrics.block_bootstrap_delta(block.set_index("date").sort_index(), other.set_index("date").sort_index(),
                                                               metrics.pnse_of_table, block_days=block_days, resamples=resamples)
            rows.append({"variant": variant, "window": window, "series": series, "lead": lead, "fold_year": year, "n": len(block),
                         "difference": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)
