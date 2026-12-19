import pandas as pd

from app.forecast.ffc_panel import load_ffc_panel


def write_rows(path, rows):
    pd.DataFrame(rows, columns=["node_id", "observed_on", "inflow_cfs", "outflow_cfs", "level_ft"]).to_csv(path, index=False)


def test_one_table_per_variable_on_a_full_daily_index(tmp_path):
    file = tmp_path / "ffc.csv"
    write_rows(file, [["taunsa", "2020-07-01", 100.0, 90.0, None], ["taunsa", "2020-07-03", 120.0, 110.0, None]])
    panel = load_ffc_panel(file)
    assert set(panel) == {"inflow_cfs", "outflow_cfs", "level_ft"}
    assert panel["inflow_cfs"].index[0] == pd.Timestamp("2020-01-01")
    assert pd.isna(panel["inflow_cfs"].loc["2020-07-02", "taunsa"])  # gaps stay empty
    assert panel["outflow_cfs"].loc["2020-07-03", "taunsa"] == 110.0


def test_nowshera_single_value_is_also_its_outflow(tmp_path):
    file = tmp_path / "ffc.csv"
    write_rows(file, [["nowshera", "2020-07-01", 50.0, None, None]])
    assert load_ffc_panel(file)["outflow_cfs"].loc["2020-07-01", "nowshera"] == 50.0
