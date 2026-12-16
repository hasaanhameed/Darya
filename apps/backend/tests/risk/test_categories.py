from app.risk.categories import category_for_flow, rank

LIMITS = {"low_cfs": 200_000, "medium_cfs": 350_000, "high_cfs": 500_000, "very_high_cfs": 700_000,
          "exceptional_cfs": 900_000}


def test_flow_below_low_limit_is_normal():
    assert category_for_flow(199_999, LIMITS) == "normal"


def test_flow_at_a_limit_is_in_that_category():
    assert category_for_flow(500_000, LIMITS) == "high"


def test_missing_exceptional_limit_tops_out_at_very_high():
    limits = {**LIMITS, "exceptional_cfs": float("nan")}
    assert category_for_flow(2_000_000, limits) == "very_high"


def test_categories_rank_from_normal_to_exceptional():
    assert rank("normal") < rank("low") < rank("very_high") < rank("exceptional")
