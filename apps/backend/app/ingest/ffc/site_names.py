"""Match FFC site names, as written in the annual-report peak tables, to our node ids (ADR-050)."""

import pandas as pd

# Every site name seen in the tables → node id. None marks a site that isn't one of our nodes.
SITE_TO_NODE = {
    "TARBELA": "tarbela",
    "KALABAGH": "jinnah",  # Jinnah Barrage is at Kalabagh
    "CHASHMA": "chashma",
    "TAUNSA": "taunsa",
    "GUDDU": "guddu",
    "SUKKUR": "sukkur",
    "KOTRI": "kotri",
    "NOWSHERA": "nowshera",
    "MANGLA": "mangla",
    "RASUL": "rasul",
    "MARALA": "marala",
    "KHANKI": "khanki",
    "QADIRABAD": "qadirabad",
    "TRIMMU": "trimmu",
    "PANJNAD": "panjnad",
    "BALLOKI": "balloki",
    "BALOKI": "balloki",
    "SIDHNAI": "sidhnai",
    "SIDHANI": "sidhnai",
    "SULEMANKI": "sulemanki",
    "ISLAM": "islam",
    # Ravi sites in the tables that aren't on our river graph
    "MADHOPUR": None,
    "JASSAR": None,
    "RAVI SYPHON": None,
    "RAVI SIPHON": None,
    "SHAHDARA": None,
}


def add_node_ids(rows: pd.DataFrame) -> pd.DataFrame:
    """Add a `node_id` column matched from `site_as_written` (None for non-node sites).

    Names not in SITE_TO_NODE raise ValueError, so a typo in the transcription can't slip through.
    """
    names = rows["site_as_written"].str.upper().str.split().str.join(" ")
    unknown = sorted(set(names) - set(SITE_TO_NODE))
    if unknown:
        raise ValueError(f"FFC site names not in SITE_TO_NODE: {unknown}")
    return rows.assign(node_id=names.map(SITE_TO_NODE))
