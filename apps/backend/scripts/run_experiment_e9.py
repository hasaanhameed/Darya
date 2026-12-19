"""Run E9: extreme-aware training and extrapolation (plan E9). Run from apps/backend: python -m scripts.run_experiment_e9"""

import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import neural_experiment as ne
from app.forecast import reporting
from app.forecast.baselines import GradientBoosting, Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame, usable_rows
from app.forecast.extrapolation import PeakWeighted, ScaledEvents, scale_flow_columns, upper_tail_scores
from app.forecast.folds import ALL_FOLD_YEARS, train_dates
from app.forecast.panel import build_views, load_panel
from app.forecast.reference_tables import read_ffc_thresholds
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E9.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E9"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E9"
UPSTREAM_PREFIXES = {"jinnah_outflow": ("tarbela_", "ghazi_barotha_", "warsak_"),
                     "chashma_outflow": ("tarbela_", "ghazi_barotha_", "warsak_", "jinnah_")}


def specs() -> list[ModelSpec]:
    alphas = CONFIG["ridge"]["alpha_grid"]
    factors = tuple(CONFIG["augmentation"]["factors"])
    boosting = [(l, t) for l in CONFIG["lightgbm"]["leaves_grid"] for t in CONFIG["lightgbm"]["trees_grid"]]
    return [
        ModelSpec("ridge", lambda a: Ridge(a), alphas),
        ModelSpec("ridge_peak_weighted", lambda a: PeakWeighted(a), alphas),
        ModelSpec("ridge_scaled_events", lambda a: ScaledEvents(Ridge(a), factors), alphas),
        ModelSpec("ridge_peak_weighted_scaled_events", lambda a: ScaledEvents(PeakWeighted(a), factors), alphas),
        ModelSpec("lightgbm", lambda p: GradientBoosting(*p), boosting),
        ModelSpec("lightgbm_scaled_events", lambda p: ScaledEvents(GradientBoosting(*p), factors), boosting),
    ]


def stress_test(spec: ModelSpec, tables, years, scales, lead: int = 2) -> pd.DataFrame:
    """Predicted mean monsoon flow at Jinnah and Chashma when the upstream flows the model sees are multiplied."""
    rows = []
    from app.forecast.evaluation import choose_parameter
    for series in UPSTREAM_PREFIXES:
        table = tables[series]
        for year in years:
            train = usable_rows(table, lead, train_dates(table.index, [year]))
            model = spec.make(choose_parameter(spec, table, lead, year)).fit(train, lead)
            test = table[(table.index.year == year) & table.index.month.isin([7, 8, 9])].dropna(subset=["base_cfs"])
            upstream_peak = np.expm1(test[[c for c in test.columns if c.startswith("tarbela_outflow_lag1")]].max().max())
            training_peak = np.expm1(train[[c for c in train.columns if c.startswith("tarbela_outflow_lag1")]].max().max())
            for scale in scales:
                shifted = scale_flow_columns(test, scale, UPSTREAM_PREFIXES[series])
                rows.append({"model": spec.name, "series": series, "fold_year": year, "scale": scale,
                             "mean_forecast_cfs": float(model.predict_cfs(shifted, lead).mean()),
                             "scaled_tarbela_peak_over_training_max": float(scale * upstream_peak / training_peak)})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    views = build_views(load_panel(dataset))
    tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}
    frames, stress = [], []
    for spec in specs():
        frames.append(forecast_frame(spec, tables, ALL_FOLD_YEARS).assign(seed=0))
        stress.append(stress_test(spec, tables, CONFIG["folds"]["primary_years"], CONFIG["stress"]["scales"]))
        print(f"{spec.name} done at {time.perf_counter() - started:.0f}s", flush=True)
    frame = pd.concat(frames, ignore_index=True).drop(columns=["parameter"])
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    stress = pd.concat(stress, ignore_index=True)
    stress.to_csv(REPORT_DIR / "stress_test_upstream_scale.csv", index=False)

    scores = score_frame(frame, ne.GROUP_OF)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    thresholds = read_ffc_thresholds().set_index("node_id")
    low = {t.key: float(thresholds.loc[t.node_id, "low_cfs"]) for t in TARGETS if t.variable == "outflow_cfs"}
    medium = {key: float(thresholds.loc[key.split("_")[0], "medium_cfs"]) for key in low}
    tail_low = upper_tail_scores(frame, low).assign(tail="at_or_above_FFC_Low")
    tail_medium = upper_tail_scores(frame, medium).assign(tail="at_or_above_FFC_Medium")
    tails = pd.concat([tail_low, tail_medium])
    tails.to_csv(REPORT_DIR / "upper_tail_scores.csv", index=False)

    import matplotlib.pyplot as plt
    figure, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
    for row, series in enumerate(UPSTREAM_PREFIXES):
        for column, year in enumerate(CONFIG["folds"]["primary_years"]):
            axis = axes[row, column]
            for model, part in stress[(stress["series"] == series) & (stress["fold_year"] == year)].groupby("model"):
                part = part.sort_values("scale")
                axis.plot(part["scale"], part["mean_forecast_cfs"] / part["mean_forecast_cfs"].iloc[0], marker="o", label=model)
            axis.plot([1, 3], [1, 3], color="black", linewidth=0.8, linestyle=":", label="proportional")
            axis.set_title(f"{series}, {year}, lead 2", fontsize=9)
            axis.set_ylabel("Forecast relative to scale 1")
    axes[1, 0].set_xlabel("Upstream flows multiplied by")
    axes[1, 1].set_xlabel("Upstream flows multiplied by")
    axes[0, 0].legend(fontsize=6)
    reporting.save(figure, REPORT_DIR / "stress_test_upstream_scale.png")

    summary = tails[(tails["fold_year"].isin(CONFIG["folds"]["primary_years"])) & (tails["lead"] == 2)]
    pivot = summary.pivot_table(index=["tail", "series", "fold_year"], columns="model", values="tail_pnse").round(2)
    pivot.to_csv(REPORT_DIR / "upper_tail_pnse_lead2.csv")
    bias = summary.pivot_table(index=["tail", "series", "fold_year"], columns="model", values="bias_ratio").round(2)
    bias.to_csv(REPORT_DIR / "upper_tail_bias_ratio_lead2.csv")
    print(pivot.to_string())
    print(bias.to_string())
    group = scores[(scores["period"] == "monsoon") & scores["fold_year"].isin(CONFIG["folds"]["primary_years"])]
    print(group.groupby(["model", "group", "fold_year", "lead"])["pnse"].median().unstack("lead").round(2).to_string())
    print(f"E9 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
