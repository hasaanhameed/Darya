"""Daily panel of FFC measured flows (ffc_daily_flows), shaped like panel.load_panel, for the R5F rerun.

FFC dates are kept as printed (ADR-052). The panel only holds FFC values, so the one-day offset against
WAPDA at the dams does not matter here: no WAPDA value is joined to it.
Nowshera is a river gauge with one value (stored as inflow). It is also the flow passing downstream, so it is
copied to outflow, which is what the "upstream" features read.
"""

from pathlib import Path

import pandas as pd

VARIABLES = ["inflow_cfs", "outflow_cfs", "level_ft"]
SINGLE_VALUE_GAUGES = ["nowshera"]


def load_ffc_panel(ffc_file: Path) -> dict[str, pd.DataFrame]:
    """One day-by-node table per variable, from 1 Jan of the first season to 31 Dec of the last (gaps stay empty)."""
    rows = pd.read_csv(ffc_file, parse_dates=["observed_on"])
    days = pd.date_range(f"{rows['observed_on'].dt.year.min()}-01-01", f"{rows['observed_on'].dt.year.max()}-12-31", freq="D")
    panel = {variable: rows.pivot(index="observed_on", columns="node_id", values=variable).reindex(days)
             for variable in VARIABLES}
    for gauge in SINGLE_VALUE_GAUGES:
        if gauge in panel["inflow_cfs"].columns:
            panel["outflow_cfs"][gauge] = panel["inflow_cfs"][gauge]
    return panel
