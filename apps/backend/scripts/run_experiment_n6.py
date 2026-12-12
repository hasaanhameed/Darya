"""Run N6: end-to-end backtest of the candidate system. From apps/backend: python -m scripts.run_experiment_n6

System: peak-weighted ridge, spread from its own earlier out-of-sample errors, AgACI intervals, FFC category probabilities.
Everything is fitted on years before the test year (2025, 2026). Each stage is saved to experiments/runs/N6/, so a rerun resumes.
"""

import hashlib
import os
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics
from app.forecast import neural_experiment as ne
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, score_frame, summarise_by_group
from app.forecast.extrapolation import PeakWeighted
from app.forecast.panel import build_views, load_panel
from app.forecast.probabilistic_evaluation import GROUP_OF, ROW_KEYS, row_scores
from app.forecast.probabilistic_forecast import NOMINAL_LEVELS, ProbForecast, with_adaptive_conformal
from app.forecast.probabilistic_scores import block_bootstrap_ratio
from app.forecast.system_backtest import dark_gauge_forecasts, forward_forecasts
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGET_BY_KEY, TARGETS
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "N6.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "N6"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "N6"
YEARS = CONFIG["folds"]["test_years"]
ALPHAS = CONFIG["ridge"]["alpha_grid"]
BLOCK_DAYS, RESAMPLES = CONFIG["bootstrap"]["block_days"], CONFIG["bootstrap"]["resamples"]
SPECS = {"peak_weighted": ModelSpec("peak_weighted", lambda a: PeakWeighted(a), ALPHAS),
         "ridge": ModelSpec("ridge", lambda a: Ridge(a), ALPHAS)}


def base_forecasts(name: str, tables) -> tuple[pd.DataFrame, ProbForecast, ProbForecast]:
    """Point frame and probabilistic forecasts of one model, from a checkpoint or computed and saved."""
    path = RUN_DIR / f"{name}_stage1"
    if (path.with_suffix(".npz")).exists():
        saved = np.load(path.with_suffix(".npz"))
        points = pd.read_csv(RUN_DIR / f"{name}_points.csv.gz", parse_dates=["date", "issue_date"])
        meta = points[["date", "issue_date", "series", "lead", "fold_year", "obs", "base"]]
        print(f"{name}: loaded from checkpoint", flush=True)
        return points, ProbForecast(name, -1, meta, saved["model"]), ProbForecast("persistence_spread", -1, meta, saved["reference"])
    points, model, reference = forward_forecasts(SPECS[name], tables, YEARS, name)
    points.to_csv(RUN_DIR / f"{name}_points.csv.gz", index=False)
    np.savez_compressed(path.with_suffix(".npz"), model=model.quantiles, reference=reference.quantiles)
    return points, model, reference


def with_agaci(forecast: ProbForecast, name: str) -> ProbForecast:
    """AgACI intervals around the forecast's own intervals, from a checkpoint or computed and saved."""
    path = RUN_DIR / f"agaci_{name}.npz"
    if path.exists():
        saved = np.load(path)
        return forecast.renamed(f"{name}_agaci", {n: (saved[f"low_{n}"], saved[f"high_{n}"]) for n in NOMINAL_LEVELS})
    adapted = with_adaptive_conformal(forecast, name)[f"{name}_agaci"]
    np.savez_compressed(path, **{f"{kind}_{n}": adapted.intervals[n][i] for n in NOMINAL_LEVELS for i, kind in enumerate(("low", "high"))})
    return adapted


def monsoon_only(rows: pd.DataFrame) -> pd.DataFrame:
    return rows[rows["date"].dt.month.isin([7, 8, 9])]


def ratio_with_interval(rows: pd.DataFrame, numerator: str, denominator: str | None) -> tuple[float, float, float]:
    """Sum(numerator)/sum(denominator), or its mean when `denominator` is None, with a block-bootstrap interval."""
    day = (rows["date"] - pd.Timestamp("2020-01-01")).dt.days.to_numpy()
    totals = np.ones(len(rows)) if denominator is None else rows[denominator].to_numpy()
    return block_bootstrap_ratio(day, rows[numerator].to_numpy(), totals, BLOCK_DAYS, RESAMPLES)


def skill_table(model_rows: pd.DataFrame, reference_rows: pd.DataFrame, model: str, reference: str) -> pd.DataFrame:
    """Score ratio model/reference (below 1 is better) per year and group, for CRPS, RPS and the Brier scores of Low and Medium."""
    reference_rows = reference_rows.rename(columns={c: f"{c}_ref" for c in reference_rows.columns if c not in ROW_KEYS + ["group"]})
    rows = monsoon_only(model_rows.merge(reference_rows.drop(columns=["group"]), on=ROW_KEYS))
    for category in ("low", "medium"):
        rows[f"brier_{category}"] = (rows[f"p_{category}"] - rows[f"o_{category}"]) ** 2
        rows[f"brier_{category}_ref"] = (rows[f"p_{category}_ref"] - rows[f"o_{category}_ref"]) ** 2
    out = []
    for year, year_rows in rows.groupby("fold_year"):
        for group_name, part in [("all", year_rows)] + list(year_rows.groupby("group")):
            for metric in ("crps_cfs", "rps", "brier_low", "brier_medium"):
                scored = part.dropna(subset=[metric, f"{metric}_ref"])
                if len(scored) < 30 or scored[f"{metric}_ref"].sum() == 0:
                    continue
                ratio, low, high = ratio_with_interval(scored, metric, f"{metric}_ref")
                out.append({"model": model, "reference": reference, "fold_year": year, "group": group_name, "metric": metric,
                            "n": len(scored), "ratio": ratio, "ci_low": low, "ci_high": high})
    return pd.DataFrame(out)


def coverage_table(rows: pd.DataFrame, model: str) -> pd.DataFrame:
    """Monsoon coverage of the 80% and 95% intervals per year, group and subset (all days; days at or above the Low flood level)."""
    rows = monsoon_only(rows)
    out = []
    for year, year_rows in rows.groupby("fold_year"):
        for group_name, part in [("all", year_rows)] + list(year_rows.groupby("group")):
            for subset, chosen in (("all_days", np.ones(len(part), dtype=bool)), ("observed_ge_low", (part["o_low"] == 1).to_numpy())):
                if chosen.sum() < 20:
                    continue
                for label in (80, 95):
                    coverage, low, high = ratio_with_interval(part[chosen], f"covered_{label}", None)
                    out.append({"model": model, "fold_year": year, "group": group_name, "subset": subset, "nominal": label,
                                "n": int(chosen.sum()), "coverage": coverage, "ci_low": low, "ci_high": high,
                                "mean_width_cfs": part[chosen][f"width_{label}_cfs"].mean()})
    return pd.DataFrame(out)


def paired_pnse(frame: pd.DataFrame, pairs: list[tuple[str, str]]) -> pd.DataFrame:
    """Persistence-NSE of the first model minus the second, per series, lead and year (monsoon), with a 95% block-bootstrap interval."""
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9])]
    rows = []
    for (series, lead, year), block in monsoon.groupby(["series", "lead", "fold_year"]):
        by_model = {m: part.set_index("date").sort_index() for m, part in block.groupby("model")}
        for model, reference in pairs:
            if model not in by_model or reference not in by_model:
                continue
            estimate, low, high = metrics.block_bootstrap_delta(by_model[model], by_model[reference], metrics.pnse_of_table, resamples=RESAMPLES)
            rows.append({"model": model, "reference": reference, "series": series, "lead": lead, "fold_year": year,
                         "pnse_difference": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def dark_gauge_stage(views) -> pd.DataFrame:
    path = RUN_DIR / "dark_gauge_forecasts.csv.gz"
    if path.exists():
        return pd.read_csv(path, parse_dates=["date"])
    upstream = CONFIG["outage"]["upstream"]
    tables = {s: build_table(views, TARGET_BY_KEY[s], DEFAULT_GROUPS) for s in upstream}
    frame = dark_gauge_forecasts(SPECS["peak_weighted"], tables, upstream, CONFIG["outage"]["scenarios"], YEARS)
    frame.to_csv(path, index=False)
    return frame


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    views = build_views(load_panel(dataset))
    tables = {t.key: build_table(views, t, DEFAULT_GROUPS) for t in TARGETS}

    peak_points, peak, reference = base_forecasts("peak_weighted", tables)
    ridge_points, ridge, _ = base_forecasts("ridge", tables)
    print(f"forecasts ready ({time.perf_counter() - started:.0f}s)", flush=True)
    arms = {"system": with_agaci(peak, "peak_weighted"), "system_without_agaci": peak, "ridge_agaci": with_agaci(ridge, "ridge"),
            "persistence_agaci": with_agaci(reference, "persistence_spread"), "persistence_spread": reference}
    print(f"AgACI ready ({time.perf_counter() - started:.0f}s)", flush=True)
    rows = {name: row_scores(forecast) for name, forecast in arms.items()}

    coverage = pd.concat([coverage_table(r, name) for name, r in rows.items()], ignore_index=True)
    coverage.to_csv(REPORT_DIR / "coverage.csv", index=False)
    skill = pd.concat([skill_table(rows[m], rows[r], m, r) for m, r in (
        ("system", "persistence_spread"), ("system", "persistence_agaci"), ("system", "ridge_agaci"),
        ("system_without_agaci", "persistence_spread"))], ignore_index=True)
    skill.to_csv(REPORT_DIR / "probabilistic_skill.csv", index=False)

    persistence = peak_points.assign(model="persistence", pred=peak_points["base"])
    point_frame = pd.concat([peak_points.drop(columns=["issue_date", "parameter"]).assign(model="peak_weighted"),
                             ridge_points.drop(columns=["issue_date", "parameter"]).assign(model="ridge"),
                             persistence.drop(columns=["issue_date", "parameter"])], ignore_index=True)
    summary = summarise_by_group(score_frame(point_frame, ne.GROUP_OF))
    summary.to_csv(REPORT_DIR / "point_scores_by_group.csv", index=False)
    paired = paired_pnse(point_frame, [("peak_weighted", "persistence"), ("ridge", "persistence"), ("peak_weighted", "ridge")])
    paired["group"] = paired["series"].map(GROUP_OF)
    paired.to_csv(REPORT_DIR / "point_paired_differences.csv", index=False)
    print(f"point and probabilistic scores written ({time.perf_counter() - started:.0f}s)", flush=True)

    dark = dark_gauge_stage(views)
    dark_summary = score_frame(dark, ne.GROUP_OF)
    dark_summary[dark_summary["period"] == "monsoon"].to_csv(REPORT_DIR / "dark_gauge_scores.csv", index=False)
    pairs = [(f"{s}|fill_first", f"{s}|plain") for s in CONFIG["outage"]["scenarios"]]
    pairs += [(f"{s}|fill_first", "all_gauges|plain") for s in CONFIG["outage"]["scenarios"]]
    pairs += [(f"{s}|plain", "all_gauges|plain") for s in CONFIG["outage"]["scenarios"]]
    paired_dark = paired_pnse(dark, pairs)
    paired_dark.to_csv(REPORT_DIR / "dark_gauge_paired_differences.csv", index=False)

    print(coverage[(coverage["nominal"] == 80) & (coverage["group"] == "all") & (coverage["subset"] == "all_days")]
          .pivot_table(index=["fold_year"], columns="model", values="coverage").round(3).to_string())
    print(skill[(skill["group"] == "all")].round(3).to_string())
    for (model, year), part in coverage[coverage["nominal"] == 80].groupby(["model", "fold_year"]):
        log_run("N6", f"{model}_{year}", {"model": model, "fold_year": year},
                {f"coverage80_{r.group}_{r.subset}": r.coverage for r in part.itertuples()}, sha256)
    print(f"N6 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
