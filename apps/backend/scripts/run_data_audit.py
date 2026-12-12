"""Compute the E0 data-card tables and figures from the frozen dataset (plan E0, steps 2 and 3).

Reads only the frozen file named in experiments/reports/E0/dataset_manifest.json, never the database.
Writes CSV tables and PNG figures to experiments/reports/E0/ and prints the main numbers.

Run from apps/backend (after scripts.build_forecast_dataset):
    python -m scripts.run_data_audit
"""

import json
import tomllib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write files only, no window
import matplotlib.pyplot as plt
import pandas as pd

from app.forecast import data_audit
from app.forecast.dataset_freeze import read_frozen
from app.forecast.long_table import GLOFAS_SOURCE, WAPDA_SOURCE
from app.forecast.reference_tables import read_ffc_thresholds, read_node_types, read_river_edges

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG_FILE = BACKEND_DIR / "experiments" / "configs" / "E0.toml"
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E0"

WAPDA_NODES = ["tarbela", "ghazi_barotha", "warsak", "jinnah", "chashma", "mangla"]
# Pairs with measured flow at both ends: upstream outflow -> downstream inflow (two-hop pairs included)
MEASURED_PAIRS = [("tarbela", "ghazi_barotha"), ("ghazi_barotha", "jinnah"), ("jinnah", "chashma"),
                  ("tarbela", "jinnah"), ("warsak", "jinnah"), ("tarbela", "chashma")]
# Published travel time for the two-hop pairs (Werner & van Dijk 2005); one-hop pairs use river_edges.csv
PUBLISHED_TWO_HOP_DAYS = {("tarbela", "jinnah"): 3.0, ("tarbela", "chashma"): 3.5, ("warsak", "jinnah"): None}
THRESHOLD_LINES = [("low_cfs", "FFC Low", ":"), ("medium_cfs", "FFC Medium", "--"), ("high_cfs", "FFC High", "-.")]


def without_years(series: pd.Series, years: list[int]) -> pd.Series:
    return series.mask(series.index.year.isin(years))


def travel_time_table(long, edges, config) -> pd.DataFrame:
    """Best cross-correlation lag per pair, from measured flows and from GloFAS, outside the test years."""
    test_years, max_lag, months = (config["seasons"]["test_years"], config["travel_time"]["max_lag_days"],
                                   config["travel_time"]["months"])
    published = edges.set_index(["upstream_node_id", "downstream_node_id"])["prior_travel_days"].to_dict()
    published.update(PUBLISHED_TWO_HOP_DAYS)
    pairs = [(u, d) for u, d in edges[["upstream_node_id", "downstream_node_id"]].itertuples(index=False)]
    pairs += [pair for pair in MEASURED_PAIRS if pair not in pairs]
    rows = []
    for upstream, downstream in pairs:
        row = {"upstream": upstream, "downstream": downstream, "published_days": published.get((upstream, downstream))}
        for label, source, up_variable, down_variable in [
            ("measured", WAPDA_SOURCE, "outflow_cfs", "inflow_cfs"),
            ("glofas", GLOFAS_SOURCE, "discharge_m3s", "discharge_m3s"),
        ]:
            up = without_years(data_audit.daily_series(long, source, upstream, up_variable), test_years)
            down = without_years(data_audit.daily_series(long, source, downstream, down_variable), test_years)
            if up.empty or down.empty:
                continue
            correlations = data_audit.lagged_correlations(up, down, max_lag, months)
            row[f"{label}_best_lag_days"] = int(correlations.idxmax())
            row[f"{label}_correlation"] = round(correlations.max(), 2)
        rows.append(row)
    return pd.DataFrame(rows)


def volume_balance(long) -> pd.DataFrame:
    """Monthly volume ratios between neighbouring measured sites (should be steady if units and ratings hold)."""
    def series(node, variable):
        return data_audit.daily_series(long, WAPDA_SOURCE, node, variable)

    checks = {
        "ghazi_barotha inflow / tarbela outflow": (series("ghazi_barotha", "inflow_cfs"), [series("tarbela", "outflow_cfs")]),
        "jinnah inflow / (tarbela + warsak outflow)": (series("jinnah", "inflow_cfs"),
                                                       [series("tarbela", "outflow_cfs"), series("warsak", "outflow_cfs")]),
        "chashma inflow / jinnah outflow": (series("chashma", "inflow_cfs"), [series("jinnah", "outflow_cfs")]),
    }
    parts = [data_audit.monthly_volume_ratio(down, ups).rename("ratio").to_frame().assign(check=name)
             for name, (down, ups) in checks.items()]
    return pd.concat(parts).rename_axis("month").reset_index()


def plot_gap_heatmap(days: pd.DataFrame, node_types: pd.DataFrame, path: Path) -> None:
    figure, axis = plt.subplots(figsize=(9, 7))
    image = axis.imshow(days.to_numpy(), cmap="Blues", vmin=0, vmax=366, aspect="auto")
    axis.set_xticks(range(len(days.columns)), days.columns)
    groups = node_types.set_index("node_id")["report_group"]
    axis.set_yticks(range(len(days.index)), [f"{node} ({groups[node]})" for node in days.index])
    for (row, column), value in pd.DataFrame(days.to_numpy()).stack().items():
        if value:
            axis.text(column, row, int(value), ha="center", va="center", fontsize=7,
                      color="white" if value > 250 else "black")
    figure.colorbar(image, label="days with usable measured outflow")
    axis.set_title("Measured outflow (WAPDA): usable days per node and year\n15 of 21 nodes have no measured flow")
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)


def plot_hydrographs(long, thresholds: pd.DataFrame, years: list[int], path: Path) -> None:
    limits = thresholds.set_index("node_id")
    figure, axes = plt.subplots(len(WAPDA_NODES), len(years), figsize=(12, 15), sharex="col")
    for row, node in enumerate(WAPDA_NODES):
        for column, year in enumerate(years):
            axis = axes[row, column]
            start, end = pd.Timestamp(f"{year}-06-01"), pd.Timestamp(f"{year}-10-31")
            for source, variable, label, style, scale in [
                (WAPDA_SOURCE, "outflow_cfs", "outflow (WAPDA)", "-", 1),
                (WAPDA_SOURCE, "inflow_cfs", "inflow (WAPDA)", "-", 1),
                (GLOFAS_SOURCE, "discharge_m3s", "GloFAS (modelled)", ":", data_audit.CFS_PER_M3S),
            ]:
                values = data_audit.daily_series(long, source, node, variable)
                values = values[(values.index >= start) & (values.index <= end)] * scale / 1000
                axis.plot(values.index, values.to_numpy(), style, linewidth=1, label=label)
            if node in limits.index:
                for column_name, label, style in THRESHOLD_LINES:
                    axis.axhline(limits.loc[node, column_name] / 1000, color="grey", linestyle=style,
                                 linewidth=0.8, label=label)
            axis.set_title(f"{node}, {year}", fontsize=9)
            axis.set_ylabel("thousand cusecs")
            axis.tick_params(axis="x", labelrotation=30, labelsize=7)
    axes[0, 0].legend(fontsize=7, loc="upper left")
    figure.suptitle("Jun–Oct flows at the measured nodes, test seasons 2022 and 2025")
    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)


def plot_withdrawal(withdrawal: pd.DataFrame, path: Path) -> None:
    figure, axis = plt.subplots(figsize=(9, 5))
    for node, rows in withdrawal.groupby("node_id"):
        axis.plot(rows["month"], rows["median"] / 1000, marker="o", label=node)
    axis.axhline(0, color="black", linewidth=0.6)
    axis.set_xticks(range(1, 13))
    axis.set_xlabel("calendar month")
    axis.set_ylabel("median inflow − outflow (thousand cusecs)")
    axis.set_title("Inflow minus outflow by month (barrages: canal withdrawal; dams: also storage change)")
    axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)


def main() -> None:
    config = tomllib.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    manifest = json.loads((BACKEND_DIR / config["dataset"]["manifest"]).read_text(encoding="utf-8"))
    long = read_frozen(REPO_ROOT / manifest["dataset_file"])
    thresholds, node_types, edges = read_ffc_thresholds(), read_node_types(), read_river_edges()
    node_order = node_types["node_id"].tolist()
    test_years = config["seasons"]["test_years"]
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 200)

    days = data_audit.measured_days_by_year(long, node_order, config["seasons"]["gap_years"])
    days.to_csv(REPORT_DIR / "measured_days_by_year.csv")
    plot_gap_heatmap(days, node_types, REPORT_DIR / "gap_heatmap.png")
    print("Usable measured outflow days per year:\n", days.loc[WAPDA_NODES].to_string())

    peaks = pd.concat([
        data_audit.yearly_peaks(long, WAPDA_SOURCE, "outflow_cfs").assign(series="outflow_cfs (WAPDA)"),
        data_audit.yearly_peaks(long, WAPDA_SOURCE, "inflow_cfs").assign(series="inflow_cfs (WAPDA)"),
        data_audit.yearly_peaks(long, GLOFAS_SOURCE, "discharge_m3s").assign(series="discharge_m3s (GloFAS)"),
    ])
    peaks["value_cfs"] = peaks["value"].where(~peaks["series"].str.contains("GloFAS"),
                                              peaks["value"] * data_audit.CFS_PER_M3S).round()
    peaks = peaks.merge(thresholds[["node_id", "high_cfs", "historic_peak_cfs", "historic_peak_on"]],
                        on="node_id", how="left")
    peaks["share_of_historic_peak"] = (peaks["value_cfs"] / peaks["historic_peak_cfs"]).round(2)
    peaks.to_csv(REPORT_DIR / "yearly_peaks.csv", index=False)
    print("\nMeasured yearly peaks:\n", peaks[peaks["series"].str.contains("WAPDA")]
          .pivot_table(index=["node_id", "series"], columns="year", values="value_cfs").to_string())
    glofas_peaks = peaks[peaks["series"].str.contains("GloFAS")]
    print("\nGloFAS yearly peak / historic peak (median over years, and max):\n",
          glofas_peaks.groupby("node_id")["share_of_historic_peak"].agg(["median", "max"]).to_string())

    above = data_audit.capacity_exceedances(long, thresholds)
    above.to_csv(REPORT_DIR / "capacity_exceedances.csv", index=False)
    print("\nDays above design capacity:\n", above.groupby(["source", "node_id"]).size().to_string()
          if len(above) else "(none)")

    withdrawal = data_audit.withdrawal_by_month(long)
    withdrawal.to_csv(REPORT_DIR / "withdrawal_by_month.csv", index=False)
    plot_withdrawal(withdrawal, REPORT_DIR / "withdrawal_by_month.png")
    print("\nMedian inflow - outflow by month (cfs):\n",
          withdrawal.pivot(index="node_id", columns="month", values="median").round(-2).to_string())

    patterns = data_audit.reporting_patterns(long)
    patterns.to_csv(REPORT_DIR / "reporting_patterns.csv")
    print("\nReporting patterns:\n", patterns.to_string())

    categories = data_audit.category_days_by_year(long, thresholds)
    categories.to_csv(REPORT_DIR / "category_days_by_year.csv")
    print("\nDays of measured outflow at or above each FFC category:\n", categories.to_string())

    ratio = data_audit.measured_to_glofas_ratio_by_year(long, WAPDA_NODES)
    ratio.round(2).to_csv(REPORT_DIR / "measured_to_glofas_ratio_by_year.csv")
    print("\nMeasured inflow / GloFAS, by year:\n", ratio.round(2).to_string())

    balance = volume_balance(long)
    balance.to_csv(REPORT_DIR / "volume_balance_by_month.csv", index=False)
    print("\nMonthly volume ratios:\n", balance.groupby("check")["ratio"].describe().round(2).to_string())

    travel = travel_time_table(long, edges, config)
    travel.to_csv(REPORT_DIR / "travel_times.csv", index=False)
    print("\nTravel times:\n", travel.to_string())

    flags = data_audit.flag_counts(long)
    flags.to_csv(REPORT_DIR / "flag_counts.csv", index=False)
    print("\nFlags:\n", flags.to_string())

    plot_hydrographs(long, thresholds, test_years, REPORT_DIR / "hydrographs_2022_2025.png")
    print(f"\nWrote tables and figures to {REPORT_DIR}")


if __name__ == "__main__":
    main()
