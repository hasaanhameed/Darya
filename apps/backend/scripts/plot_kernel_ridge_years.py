"""Figure for the write-up: kernel ridge minus ridge, by year, at the three confirmed cells (R5 and R5C).

From apps/backend: python -m scripts.plot_kernel_ridge_years. Reads only committed report CSVs; writes
experiments/reports/R5C/gain_by_year.png.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

REPORTS = Path(__file__).resolve().parents[1] / "experiments" / "reports"
CELLS = [("chashma_outflow", 1, "Chashma outflow, lead 1"), ("tarbela_outflow", 3, "Tarbela outflow, lead 3"),
         ("tarbela_outflow", 7, "Tarbela outflow, lead 7")]
MARK, TEXT, MUTED = "#257de0", "#191919", "#666666"


def main() -> None:
    differences = pd.concat([pd.read_csv(REPORTS / "R5" / "paired_differences.csv"),
                             pd.read_csv(REPORTS / "R5C" / "paired_differences.csv")])
    differences = differences[(differences["variant"] == "kernel_ridge") & (differences["window"] == "may_sep")]
    figure, axes = plt.subplots(1, 3, figsize=(9, 3.2), sharey=True)
    for axis, (series, lead, title) in zip(axes, CELLS):
        rows = differences[(differences["series"] == series) & (differences["lead"] == lead)].sort_values("fold_year")
        years = rows["fold_year"].astype(str)
        axis.axhline(0, color=MUTED, linewidth=1)
        axis.vlines(years, rows["ci_low"], rows["ci_high"], color=MARK, linewidth=2)
        axis.plot(years, rows["difference"], "o", color=MARK, markersize=8, markeredgecolor="white", markeredgewidth=2)
        axis.set_title(title, fontsize=10, color=TEXT, loc="left")
        axis.tick_params(colors=MUTED, labelsize=9)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axis.spines[side].set_color(MUTED)
    axes[0].set_ylabel("Persistence-NSE gain over ridge\n(dot: May–Sep; bar: 95% interval)", fontsize=9, color=TEXT)
    figure.text(0.01, 0.01, "2022: cross-validated; 2024, 2025, 2026: forward in time.", fontsize=8, color=MUTED)
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    figure.savefig(REPORTS / "R5C" / "gain_by_year.png", dpi=200)


if __name__ == "__main__":
    main()
