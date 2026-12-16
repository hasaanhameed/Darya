"""FFC flood categories (Low → Exceptional) and how a flow maps onto them."""

import math

CATEGORY_ORDER = ["normal", "low", "medium", "high", "very_high", "exceptional"]
CATEGORY_LABEL = {
    "normal": "Normal", "low": "Low", "medium": "Medium", "high": "High", "very_high": "Very High",
    "exceptional": "Exceptional",
}
LIMIT_COLUMNS = ["low_cfs", "medium_cfs", "high_cfs", "very_high_cfs", "exceptional_cfs"]


def category_for_flow(flow_cfs: float, limits: dict[str, float]) -> str:
    """The highest category whose limit the flow reaches. Below the Low limit is Normal.

    `limits` has low_cfs ... exceptional_cfs; a missing (NaN or None) limit is skipped.
    """
    category = "normal"
    for name, column in zip(CATEGORY_ORDER[1:], LIMIT_COLUMNS):
        limit = limits.get(column)
        if limit is not None and not math.isnan(limit) and flow_cfs >= limit:
            category = name
    return category


def rank(category: str) -> int:
    return CATEGORY_ORDER.index(category)
