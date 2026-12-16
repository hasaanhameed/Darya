import pandas as pd

from app.twin.usable_values import drop_flagged_values


def test_empties_only_the_flagged_field():
    rows = pd.DataFrame({"inflow_cfs": [100.0, 200.0], "outflow_cfs": [90.0, 190.0],
                         "flags": [["suspect_inflow_cfs"], []]})
    clean = drop_flagged_values(rows, ["inflow_cfs", "outflow_cfs"])
    assert clean.inflow_cfs.isna().tolist() == [True, False]
    assert clean.outflow_cfs.tolist() == [90.0, 190.0]


def test_keeps_values_whose_flag_is_only_a_note():
    rows = pd.DataFrame({"inflow_cfs": [100.0], "flags": [["date_from_row_order"]]})
    assert drop_flagged_values(rows, ["inflow_cfs"]).inflow_cfs.tolist() == [100.0]
