"""Compare the measured FFC annual peaks with GloFAS (modelled) and WAPDA (measured) peaks (ADR-050).

The table holds one FFC peak per node and year; rows with an exclude flag are left out, including
years where the two report editions disagree (`editions_differ`). The other two peaks are the highest daily value from 1 June to 31 October:
    - GloFAS discharge, converted from m³/s to cusecs (the only unit conversion here);
    - WAPDA inflow and total outflow, at the nodes WAPDA covers (2021 onward, incl. back-filled days).
FFC values are instantaneous readings, while GloFAS and WAPDA give daily means, so those come out a
little lower even when they agree.

Run from apps/backend (after scripts.ingest_ffc_peaks has loaded the table):
    python -m scripts.compare_ffc_peaks
Writes data/ffc/processed/glofas_vs_ffc_peaks.csv and peaks_vs_wapda.csv, and prints a summary per node.
"""

import asyncio
from pathlib import Path

import pandas as pd
from sqlalchemy import select

from app.core.database import SessionLocal, engine
from app.ingest.ffc.cleaning import EXCLUDE_FLAGS
from app.models import DailyObservation, FfcAnnualPeak, GlofasDischarge

REPO_ROOT = Path(__file__).resolve().parents[3]
OUTPUT_FOLDER = REPO_ROOT / "data" / "ffc" / "processed"

CFS_PER_M3S = 35.3147
SEASON_MONTHS = range(6, 11)  # June to October
WAPDA_EXCLUDE_FLAGS = {"repeated_previous_day", "not_numeric_inflow_cfs", "not_numeric_outflow_total_cfs"}


async def read_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    async with SessionLocal() as session:
        peaks = (await session.execute(select(
            FfcAnnualPeak.node_id, FfcAnnualPeak.year, FfcAnnualPeak.peak_cfs, FfcAnnualPeak.peak_on,
            FfcAnnualPeak.report_edition, FfcAnnualPeak.flags,
        ))).all()
        glofas = (await session.execute(
            select(GlofasDischarge.node_id, GlofasDischarge.observed_on, GlofasDischarge.discharge_m3s,
                   GlofasDischarge.flags)
            .where(GlofasDischarge.node_id.in_(select(FfcAnnualPeak.node_id)))
        )).all()
        wapda = (await session.execute(select(
            DailyObservation.node_id, DailyObservation.observed_on, DailyObservation.inflow_cfs,
            DailyObservation.outflow_total_cfs, DailyObservation.flags,
        ))).all()
    await engine.dispose()
    return pd.DataFrame(peaks), pd.DataFrame(glofas), pd.DataFrame(wapda)


def usable_ffc_peaks(peaks: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The peaks with no exclude flag, and those left out because the two report editions disagree."""
    excluded = peaks["flags"].map(lambda flags: bool(EXCLUDE_FLAGS & set(flags)))
    unresolved = peaks[peaks["flags"].map(lambda flags: "editions_differ" in flags)]
    return peaks[~excluded][["node_id", "year", "peak_cfs", "peak_on", "report_edition"]], unresolved


def season_peaks(daily: pd.DataFrame, value_column: str) -> pd.DataFrame:
    """The highest daily value and its date for each node and year, from June to October."""
    daily = daily.dropna(subset=[value_column])
    daily = daily[pd.to_datetime(daily["observed_on"]).dt.month.isin(SEASON_MONTHS)]
    daily = daily.assign(year=pd.to_datetime(daily["observed_on"]).dt.year)
    top = daily.loc[daily.groupby(["node_id", "year"])[value_column].idxmax()]
    return top[["node_id", "year", value_column, "observed_on"]]


def compare_with_glofas(ffc: pd.DataFrame, glofas: pd.DataFrame) -> pd.DataFrame:
    glofas = glofas[glofas["flags"].str.len() == 0]  # both GloFAS flags mean "exclude"
    glofas = glofas.assign(glofas_peak_cfs=glofas["discharge_m3s"] * CFS_PER_M3S)
    top = season_peaks(glofas, "glofas_peak_cfs").rename(columns={"observed_on": "glofas_peak_on"})
    merged = ffc.merge(top, on=["node_id", "year"], how="inner")
    return merged.assign(
        ratio=merged["glofas_peak_cfs"] / merged["peak_cfs"],
        days_off=(pd.to_datetime(merged["glofas_peak_on"]) - pd.to_datetime(merged["peak_on"])).dt.days,
    )


def compare_with_wapda(ffc: pd.DataFrame, wapda: pd.DataFrame) -> pd.DataFrame:
    wapda = wapda[~wapda["flags"].map(lambda flags: bool(WAPDA_EXCLUDE_FLAGS & set(flags)))]
    inflow = wapda[~wapda["flags"].map(lambda flags: "suspect_inflow_cfs" in flags)]
    outflow = wapda[~wapda["flags"].map(lambda flags: "suspect_outflow_total_cfs" in flags)]
    top_in = season_peaks(inflow, "inflow_cfs").rename(columns={"inflow_cfs": "wapda_max_inflow_cfs",
                                                                "observed_on": "wapda_inflow_on"})
    top_out = season_peaks(outflow, "outflow_total_cfs").rename(columns={"outflow_total_cfs": "wapda_max_outflow_cfs",
                                                                         "observed_on": "wapda_outflow_on"})
    merged = ffc.merge(top_in, on=["node_id", "year"]).merge(top_out, on=["node_id", "year"])
    return merged.assign(
        inflow_ratio=merged["wapda_max_inflow_cfs"] / merged["peak_cfs"],
        outflow_ratio=merged["wapda_max_outflow_cfs"] / merged["peak_cfs"],
    )


def print_summaries(glofas: pd.DataFrame, wapda: pd.DataFrame, unresolved: pd.DataFrame) -> None:
    pd.set_option("display.width", 160)
    print("GloFAS vs measured FFC peaks, June-October (ratio = GloFAS / FFC; days_off = GloFAS date - FFC date)")
    summary = glofas.groupby("node_id").agg(
        years=("year", "count"),
        median_ratio=("ratio", "median"),
        worst_ratio=("ratio", "min"),
        median_abs_days_off=("days_off", lambda days: days.abs().median()),
    )
    print(summary.round(2).sort_values("median_ratio").to_string())
    print(f"\nAll node-years: {len(glofas)}, median ratio {glofas['ratio'].median():.2f}, "
          f"GloFAS below 75% of the measured peak in {(glofas['ratio'] < 0.75).mean():.0%} of them")

    print("\nWAPDA (daily means) vs FFC peaks at the shared nodes")
    print(wapda[["node_id", "year", "peak_cfs", "wapda_max_inflow_cfs", "wapda_max_outflow_cfs",
                 "inflow_ratio", "outflow_ratio"]].round(2).to_string(index=False))

    pairs = unresolved[["node_id", "year"]].drop_duplicates()
    print(f"\nNode-years left out because the two report editions disagree: {len(pairs)}")
    print(", ".join(f"{row.node_id} {row.year}" for row in pairs.itertuples()))


def main() -> None:
    peaks, glofas, wapda = asyncio.run(read_tables())
    ffc, unresolved = usable_ffc_peaks(peaks)

    glofas_comparison = compare_with_glofas(ffc, glofas)
    wapda_comparison = compare_with_wapda(ffc, wapda)

    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    glofas_comparison.to_csv(OUTPUT_FOLDER / "glofas_vs_ffc_peaks.csv", index=False)
    wapda_comparison.to_csv(OUTPUT_FOLDER / "peaks_vs_wapda.csv", index=False)
    print_summaries(glofas_comparison, wapda_comparison, unresolved)
    print(f"\nFiles: {OUTPUT_FOLDER / 'glofas_vs_ffc_peaks.csv'}, {OUTPUT_FOLDER / 'peaks_vs_wapda.csv'}")


if __name__ == "__main__":
    main()
