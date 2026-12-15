"""Flag the FFC annual peaks and keep one row per node and year (rules in ADR-050 and docs/DATA.md).

Values are never corrected. Each rule adds a True/False column, and those columns become the `flags`
list of each row. Most years are printed in both report editions (2023 and 2025), so the two copies
are compared and only one is kept.
"""

import pandas as pd

from app.ingest.ffc.peaks_reader import has_valid_grouping, is_no_reading

MONSOON_MONTHS = range(6, 11)  # June to October
EDITIONS_DIFFER_FRACTION = 0.01  # the two report editions disagree by more than 1%
UPSTREAM_MULTIPLE = 3  # a peak more than 3× the biggest upstream peak that year is suspect

# The order here is the order flags appear in each row's list
FLAG_NAMES = [
    "no_reading",
    "odd_digit_grouping",
    "date_unreadable",
    "date_year_mismatch",
    "date_outside_monsoon",
    "suspect_vs_upstream",
    "editions_differ",
]

# Rows with any of these flags must be left out of comparisons and scoring
EXCLUDE_FLAGS = {"no_reading", "odd_digit_grouping", "date_year_mismatch", "suspect_vs_upstream", "editions_differ"}

OUTPUT_COLUMNS = [
    "node_id", "year", "peak_cfs", "peak_on", "peak_raw", "date_raw", "report_edition", "flags",
    "source_file", "source_page",
]


def clean_rows(rows: pd.DataFrame, edges: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Flag parsed peak rows and keep one per node and year. `edges` is the upstream → downstream node list.

    Rows for sites that aren't our nodes must be removed before this step.
    Returns the kept rows, and every row (both editions) with a `kept` column for the review file.
    """
    rows = rows.copy()
    rows["no_reading"] = rows["peak_raw"].map(is_no_reading)
    rows["odd_digit_grouping"] = ~rows["no_reading"] & ~rows["peak_raw"].map(has_valid_grouping)
    rows["date_unreadable"] = rows["peak_on"].isna()

    peak_years = rows["peak_on"].map(lambda day: day.year if pd.notna(day) else None)
    rows["date_year_mismatch"] = rows["peak_on"].notna() & (peak_years != rows["year"])
    peak_months = rows["peak_on"].map(lambda day: day.month if pd.notna(day) else None)
    rows["date_outside_monsoon"] = rows["peak_on"].notna() & ~peak_months.isin(MONSOON_MONTHS)

    rows["suspect_vs_upstream"] = flag_suspect_vs_upstream(rows, edges)
    rows["editions_differ"] = flag_editions_differ(rows)

    rows["flags"] = [[name for name in FLAG_NAMES if row[name]] for _, row in rows[FLAG_NAMES].iterrows()]
    rows["kept"] = choose_row_per_year(rows)

    reviewed = rows[OUTPUT_COLUMNS + ["kept"]].sort_values(["node_id", "year", "report_edition"])
    kept = reviewed[reviewed["kept"]].drop(columns="kept")
    return kept.reset_index(drop=True), reviewed.reset_index(drop=True)


def usable_before_editions(rows: pd.DataFrame) -> pd.Series:
    """True for rows with no exclude flag from the checks made on each edition by itself."""
    return rows["peak_cfs"].notna() & ~rows[["no_reading", "odd_digit_grouping", "date_year_mismatch",
                                              "suspect_vs_upstream"]].any(axis=1)


def flag_editions_differ(rows: pd.DataFrame) -> pd.Series:
    """True where both editions give a usable peak for the node and year, and they differ by more than 1%.

    A broken value (e.g. a cut-off "5,28,68") isn't compared, so it doesn't count as a disagreement.
    """
    usable = rows[usable_before_editions(rows)]
    spread = usable.groupby(["node_id", "year"])["peak_cfs"].agg(["min", "max", "count"])
    differ = (spread["count"] >= 2) & ((spread["max"] - spread["min"]) > EDITIONS_DIFFER_FRACTION * spread["max"])
    keys = pd.MultiIndex.from_frame(rows[["node_id", "year"]])
    in_differing_year = pd.Series(differ.reindex(keys).fillna(False).to_numpy(), index=rows.index)
    return in_differing_year & usable_before_editions(rows)


def choose_row_per_year(rows: pd.DataFrame) -> pd.Series:
    """True for the one row kept per node and year: a row with no exclude flag if there is one, else the
    newer edition. So a broken value in one edition gives way to the good value in the other, and where
    both are good the 2025 edition is kept. If the two good values disagree, the kept row carries
    `editions_differ` and is excluded, because we can't tell which is right.
    """
    excluded = rows["flags"].map(lambda flags: bool(EXCLUDE_FLAGS & (set(flags) - {"editions_differ"})))
    order = rows.assign(excluded=excluded).sort_values(
        ["node_id", "year", "excluded", "report_edition"], ascending=[True, True, True, False]
    )
    first_per_year = order.groupby(["node_id", "year"]).head(1).index
    return pd.Series(rows.index.isin(first_per_year), index=rows.index)


def flag_suspect_vs_upstream(rows: pd.DataFrame, edges: pd.DataFrame) -> pd.Series:
    """True for both rows of a pair where a peak is more than 3× the biggest usable peak upstream.

    The comparison is within one report edition and year. We can't tell which of the two values is
    wrong (e.g. Mangla's 7,200 cusecs in 2011 makes Rasul's 131,300 look too big), so both are flagged.
    Upstream nodes with no usable value (missing, or already excluded) are skipped, and the search
    goes on to the nodes above them, e.g. Jinnah is compared with Tarbela through Ghazi Barotha.
    """
    upstream_of = edges.groupby("downstream_node_id")["upstream_node_id"].apply(list).to_dict()
    usable = rows["peak_cfs"].notna() & ~rows["no_reading"] & ~rows["odd_digit_grouping"] & ~rows["date_year_mismatch"]
    index_by_key = {(row.report_edition, row.year, row.node_id): row.Index for row in rows[usable].itertuples()}

    def nearest_usable_upstream(edition: str, year: int, node_id: str) -> list:
        """Index labels of the nearest usable rows upstream of a node."""
        found = []
        for upstream_id in upstream_of.get(node_id, []):
            index = index_by_key.get((edition, year, upstream_id))
            found += [index] if index is not None else nearest_usable_upstream(edition, year, upstream_id)
        return found

    suspect = pd.Series(False, index=rows.index)
    for key, index in index_by_key.items():
        upstream = nearest_usable_upstream(*key)
        if not upstream:
            continue
        biggest = rows.loc[upstream, "peak_cfs"].idxmax()
        if rows.at[index, "peak_cfs"] > UPSTREAM_MULTIPLE * rows.at[biggest, "peak_cfs"]:
            suspect[[index, biggest]] = True
    return suspect
