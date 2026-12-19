"""Run N5: do intervals that depend on the flow level fix the under-coverage at high flows? From apps/backend: python -m scripts.run_experiment_n5

Needs the stored E6 CMAL forecasts in experiments/runs/E6/ (run E6 first if they are missing). No network is trained here.
Each interval arm is saved to experiments/runs/N5/ when it is done, so an interrupted run resumes.
"""

import hashlib
import os
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast.flow_scaled_interval import with_flow_scaled_intervals, with_regime_conformal
from app.forecast.probabilistic_evaluation import GROUP_OF, category_thresholds
from app.forecast.probabilistic_forecast import NOMINAL_LEVELS, ProbForecast, with_adaptive_conformal
from app.forecast.probabilistic_scores import block_bootstrap_ratio
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "N5.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "N5"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "N5"
BLOCK_DAYS, RESAMPLES = CONFIG["bootstrap"]["block_days"], CONFIG["bootstrap"]["resamples"]
SUBSETS = ["all", "outflow_all", "observed_ge_low", "issue_base_ge_low", "observed_ge_medium", "issue_base_top20pct"]


def load_base() -> ProbForecast:
    inputs = CONFIG["inputs"]
    meta = pd.read_csv(BACKEND_DIR / inputs["rows"], parse_dates=["date", "issue_date"])
    quantiles = np.load(BACKEND_DIR / inputs["quantiles"])[inputs["quantile_key"]].astype(float)
    return ProbForecast("cmal_ens", -1, meta, quantiles)


def arm(name: str, make) -> ProbForecast:
    """The base forecast with the intervals of one arm, loaded from its checkpoint or computed and saved."""
    path = RUN_DIR / f"arm_{name}.npz"
    base = load_base()
    if path.exists():
        saved = np.load(path)
        print(f"{name}: loaded from checkpoint", flush=True)
        return base.renamed(name, {n: (saved[f"low_{n}"], saved[f"high_{n}"]) for n in NOMINAL_LEVELS})
    started = time.perf_counter()
    forecast = make(base)
    np.savez_compressed(path, **{f"{kind}_{n}": forecast.intervals[n][i] for n in NOMINAL_LEVELS for i, kind in enumerate(("low", "high"))})
    if getattr(forecast, "coefficients", None) is not None:
        forecast.coefficients.to_csv(RUN_DIR / f"coefficients_{name}.csv", index=False)
    print(f"{name}: done in {time.perf_counter() - started:.0f}s", flush=True)
    return forecast.renamed(name, forecast.intervals)


def row_table(forecast: ProbForecast) -> pd.DataFrame:
    """One line per monsoon forecast: coverage, widths and interval scores of both intervals, and the subset flags."""
    meta = forecast.meta
    rows = meta[["date", "series", "lead", "fold_year"]].copy()
    obs, base = meta["obs"].to_numpy(), meta["base"].to_numpy()
    thresholds = category_thresholds()
    low_cfs = meta["series"].map({s: t[0] for s, t in thresholds.items()}).to_numpy(dtype=float)
    medium_cfs = meta["series"].map({s: t[1] for s, t in thresholds.items()}).to_numpy(dtype=float)
    top20 = meta.groupby("series")["base"].transform(lambda values: values >= values.quantile(0.8)).to_numpy()
    flags = {"all": np.ones(len(meta), dtype=bool), "outflow_all": np.isfinite(low_cfs), "observed_ge_low": obs >= low_cfs,
             "issue_base_ge_low": base >= low_cfs, "observed_ge_medium": obs >= medium_cfs, "issue_base_top20pct": top20}
    for name, flag in flags.items():
        rows[f"in_{name}"] = np.nan_to_num(flag).astype(bool)
    y = np.log1p(obs)
    for nominal in NOMINAL_LEVELS:
        label = int(round(nominal * 100))
        low, high = (np.log1p(bound) for bound in forecast.intervals[nominal])
        rows[f"covered_{label}"] = ((y >= low) & (y <= high)).astype(float)
        rows[f"width_{label}_cfs"] = forecast.intervals[nominal][1] - forecast.intervals[nominal][0]
        alpha = 1 - nominal
        rows[f"interval_score_{label}_log"] = ((high - low) + (2 / alpha) * np.clip(low - y, 0, None)
                                               + (2 / alpha) * np.clip(y - high, 0, None))
    return rows[rows["date"].dt.month.isin([7, 8, 9])]


def coverage_summary(name: str, rows: pd.DataFrame) -> pd.DataFrame:
    out = []
    for year, year_rows in rows.groupby("fold_year"):
        day = (year_rows["date"] - pd.Timestamp("2020-01-01")).dt.days.to_numpy()
        for subset in SUBSETS:
            chosen = year_rows[f"in_{subset}"].to_numpy()
            if chosen.sum() == 0:
                continue
            for label in (80, 95):
                estimate, low, high = block_bootstrap_ratio(day[chosen], year_rows[f"covered_{label}"].to_numpy()[chosen],
                                                           np.ones(chosen.sum()), BLOCK_DAYS, RESAMPLES)
                part = year_rows[chosen]
                out.append({"arm": name, "fold_year": year, "subset": subset, "nominal": label, "n": int(chosen.sum()),
                            "coverage": estimate, "ci_low": low, "ci_high": high,
                            "mean_width_cfs": part[f"width_{label}_cfs"].mean(), "mean_interval_score_log": part[f"interval_score_{label}_log"].mean()})
    return pd.DataFrame(out)


def paired_difference(rows: pd.DataFrame, reference: pd.DataFrame, name: str) -> pd.DataFrame:
    """Coverage of an arm minus coverage of AgACI on the same forecasts, with a block-bootstrap interval (days resampled together)."""
    key = ["date", "series", "lead", "fold_year"]
    paired = rows.merge(reference, on=key, suffixes=("", "_ref"))
    out = []
    for year, year_rows in paired.groupby("fold_year"):
        day = (year_rows["date"] - pd.Timestamp("2020-01-01")).dt.days.to_numpy()
        for subset in SUBSETS:
            chosen = year_rows[f"in_{subset}"].to_numpy()
            if chosen.sum() < 20:
                continue
            for label in (80, 95):
                gain = (year_rows[f"covered_{label}"] - year_rows[f"covered_{label}_ref"]).to_numpy()[chosen]
                estimate, low, high = block_bootstrap_ratio(day[chosen], gain, np.ones(chosen.sum()), BLOCK_DAYS, RESAMPLES)
                width_ratio = year_rows[f"width_{label}_cfs"][chosen].mean() / year_rows[f"width_{label}_cfs_ref"][chosen].mean()
                out.append({"arm": name, "fold_year": year, "subset": subset, "nominal": label, "n": int(chosen.sum()),
                            "coverage_gain_vs_agaci": estimate, "ci_low": low, "ci_high": high, "width_ratio": width_ratio})
    return pd.DataFrame(out)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    arms = {
        "raw": arm("raw", lambda f: f),
        "agaci": arm("agaci", lambda f: with_adaptive_conformal(f, "cmal_ens")["cmal_ens_agaci"]),
        "scaled": arm("scaled", lambda f: with_flow_scaled_intervals(f, "scaled", forward=False)),
        "regime_agaci": arm("regime_agaci", lambda f: with_regime_conformal(f, "regime_agaci")),
        "scaled_forward": arm("scaled_forward", lambda f: with_flow_scaled_intervals(f, "scaled_forward", forward=True)),
    }
    arms["scaled_agaci"] = arm("scaled_agaci", lambda f: with_adaptive_conformal(
        f.renamed("scaled", arms["scaled"].intervals), "scaled")["scaled_agaci"])
    arms["scaled_forward_agaci"] = arm("scaled_forward_agaci", lambda f: with_adaptive_conformal(
        f.renamed("scaled_forward", arms["scaled_forward"].intervals), "scaled_forward")["scaled_forward_agaci"])
    tables = {name: row_table(forecast) for name, forecast in arms.items()}
    print(f"intervals built ({time.perf_counter() - started:.0f}s)", flush=True)

    summary = pd.concat([coverage_summary(name, rows) for name, rows in tables.items()], ignore_index=True)
    summary.to_csv(REPORT_DIR / "coverage_by_arm.csv", index=False)
    paired = pd.concat([paired_difference(tables[name], tables["agaci"], name)
                        for name in ("raw", "scaled", "scaled_agaci", "regime_agaci", "scaled_forward", "scaled_forward_agaci")], ignore_index=True)
    paired.to_csv(REPORT_DIR / "coverage_gain_vs_agaci.csv", index=False)
    coefficients = pd.concat([pd.read_csv(path).assign(arm=path.stem.removeprefix("coefficients_")) for path in RUN_DIR.glob("coefficients_*.csv")])
    coefficients.groupby(["arm", "nominal"])[["intercept", "slope"]].describe().round(2).to_csv(REPORT_DIR / "multiplier_coefficients_summary.csv")
    show = summary[(summary["nominal"] == 80) & summary["subset"].isin(["all", "observed_ge_low", "issue_base_top20pct"]) & summary["fold_year"].isin([2022, 2025, 2026])]
    print(show.pivot_table(index=["fold_year", "subset", "arm"], values=["coverage", "mean_width_cfs"]).round(2).to_string())
    for (arm_name, year), part in summary[summary["nominal"] == 80].groupby(["arm", "fold_year"]):
        log_run("N5", f"{arm_name}_{year}", {"arm": arm_name, "fold_year": year},
                {f"coverage80_{r.subset}": r.coverage for r in part.itertuples()}, sha256)
    print(f"N5 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
