"""Empty the values that their own row flags as unusable, before they are used as twin state or model input.

A value is emptied when its row carries `copied_<field>`, `suspect_<field>` or `not_numeric_<field>`
(docs/DATA.md). The row itself is kept and nothing in the database changes. For the FFC flows this is the same
rule the FFC benchmark used (experiments/virtual_sensors/extract_ffc_flows.py).
"""

import pandas as pd

UNUSABLE_PREFIXES = ("copied_", "suspect_", "not_numeric_")


def drop_flagged_values(rows: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    """Empty every value in `fields` whose own field is flagged unusable. `rows` has a `flags` column of lists."""
    clean = rows.copy()
    for field in fields:
        unusable = {f"{prefix}{field}" for prefix in UNUSABLE_PREFIXES}
        bad = clean["flags"].apply(lambda flags: bool(unusable.intersection(flags or [])))
        clean[field] = clean[field].astype("float64").mask(bad)
    return clean
