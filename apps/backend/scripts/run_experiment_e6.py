"""Run E6: probabilistic forecasts and conformal coverage (plan E6). Run from apps/backend: python -m scripts.run_experiment_e6

Reads only the frozen dataset named in experiments/configs/E6.toml (and the input windows and E1 feature tables
that experiment E2 stored in experiments/runs/neural/, rebuilt when missing). Writes forecasts to experiments/runs/E6/
(git-ignored) and tables and figures to experiments/reports/E6/.
"""

import os
import pickle
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from app.forecast import neural_experiment as ne
from app.forecast import probabilistic_reporting as figures
from app.forecast import reporting
from app.forecast.cmal_model import QUANTILE_LEVELS, parameter_quantiles, pool_components
from app.forecast.neural_models import NetConfig
from app.forecast.neural_training import load_data
from app.forecast.probabilistic_evaluation import GROUP_OF, row_scores, score_forecast
from app.forecast.probabilistic_experiment import (EpochCurveJob, NetworkJob, QuantileJob, log_change_forecast,
                                                   persistence_spread_forecast, run_epoch_curve_job,
                                                   run_in_processes, run_network_job, run_quantile_job)
from app.forecast.probabilistic_forecast import (ProbForecast, concatenate, monsoon_rows, with_adaptive_conformal,
                                                 with_frozen_split_conformal)
from app.forecast.probabilistic_scores import block_bootstrap_ratio
from app.forecast.sequence_data import BASE_CHANNELS
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E6.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E6"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E6"
PRIMARY = CONFIG["folds"]["primary_test_years"]
ALL_YEARS = PRIMARY + CONFIG["folds"]["supplementary_years"]
SEEDS = CONFIG["folds"]["seeds"]
WORKERS = CONFIG["compute"]["workers"]
HEADLINE_MODELS = ["persistence_climatological_spread", "quantile_regression", "quantile_regression_cqr_frozen",
                   "mc_dropout", "deep_ensemble", "cmal_ens", "cmal_ens_frozen_split", "cmal_ens_agaci"]


def network_config(epochs: int) -> NetConfig:
    n = CONFIG["network"]
    return NetConfig(hidden=n["hidden"], dropout=n["dropout"], weight_decay=n["weight_decay"], learning_rate=n["learning_rate"],
                     epochs=epochs, hide_probability=0.0, use_ridge_offset=True)


def input_files(dataset: Path) -> tuple[str, str]:
    data_file = ne.NEURAL_DIR / "data30.pkl"
    tables_file = ne.NEURAL_DIR / "tables.pkl"
    if not (data_file.exists() and tables_file.exists() and (ne.NEURAL_DIR / "ridge_alphas.json").exists()):
        files = ne.prepare_files(dataset, 30, BASE_CHANNELS, "data30")
        return files["data"], files["tables"]
    return str(data_file), str(tables_file)


def choose_cmal_epochs(data_file: str, tables_file: str) -> tuple[int, pd.DataFrame]:
    """Epoch count with the lowest smoothed validation NLL over the supplementary years (the test year stays out)."""
    from app.forecast import folds

    max_epochs = CONFIG["network"]["max_epochs_cmal"]
    config = network_config(max_epochs)
    jobs = [EpochCurveJob(test_year, validation_year, 0, config, max_epochs, data_file, tables_file)
            for test_year in PRIMARY for validation_year in folds.inner_validation_years(test_year)]
    curves = np.array(run_in_processes(run_epoch_curve_job, jobs, WORKERS, "CMAL epoch curves"))
    mean_curve = curves.mean(axis=0)
    smooth = np.convolve(mean_curve, np.ones(3) / 3, mode="valid")
    table = pd.DataFrame({"epoch": np.arange(1, max_epochs + 1), "validation_nll_mean": mean_curve})
    return int(np.argmin(smooth)) + 2, table


def build_network_forecasts(results: list[dict], data) -> dict[str, list[ProbForecast]]:
    """CMAL per seed, the CMAL seed mixture, the deep ensemble and MC dropout, each as one forecast per fold year."""
    forecasts: dict[str, dict] = {}
    cmal = {(r["test_year"], r["seed"]): r["parameters"] for r in results if r["kind"] == "cmal"}
    mse = {(r["test_year"], r["seed"]): r for r in results if r["kind"] == "mse"}
    built = {"cmal": [], "cmal_ens": [], "mc_dropout": [], "deep_ensemble": []}
    for year in ALL_YEARS:
        for seed in SEEDS:
            built["cmal"].append(log_change_forecast(data, year, parameter_quantiles(cmal[(year, seed)]), "cmal", seed))
            built["mc_dropout"].append(log_change_forecast(data, year, mse[(year, seed)]["mc_quantiles"], "mc_dropout", seed))
        pooled = pool_components([cmal[(year, seed)] for seed in SEEDS])
        built["cmal_ens"].append(log_change_forecast(data, year, parameter_quantiles(pooled), "cmal_ens", -1))
        members = np.stack([mse[(year, seed)]["point"] for seed in SEEDS])
        spread = members.std(axis=0, ddof=1)[..., None]
        gaussian = members.mean(axis=0)[..., None] + spread * stats.norm.ppf(QUANTILE_LEVELS)
        built["deep_ensemble"].append(log_change_forecast(data, year, gaussian, "deep_ensemble", -1))
    return built


def by_seed(forecasts: list[ProbForecast]) -> dict[int, ProbForecast]:
    seeds = sorted({f.seed for f in forecasts})
    return {seed: concatenate([f for f in forecasts if f.seed == seed]) for seed in seeds}


def quantile_forecasts(tables_file: str) -> tuple[ProbForecast, dict[int, ProbForecast]]:
    jobs = [QuantileJob(target.key, year, tuple(ALL_YEARS), tables_file) for target in TARGETS for year in ALL_YEARS]
    results = run_in_processes(run_quantile_job, jobs, WORKERS, "quantile regression")
    test = concatenate([r[0] for r in results])
    calibration = {year: concatenate([r[1] for job, r in zip(jobs, results) if job.test_year == year]) for year in ALL_YEARS}
    return test, calibration


def reference_forecast(tables_file: str) -> ProbForecast:
    tables = pickle.load(open(tables_file, "rb"))
    return concatenate([persistence_spread_forecast(tables[target.key], target.key, year)
                        for target in TARGETS for year in ALL_YEARS])


def cmal_calibration(cmal_ens: ProbForecast) -> dict[int, ProbForecast]:
    """For each fold year, the monsoon of the nearest other year, forecast by the fold that held that year out."""
    from app.forecast.quantile_baseline import nearest_calibration_year

    calibration = {}
    for year in ALL_YEARS:
        other = nearest_calibration_year(year, ALL_YEARS)
        calibration[year] = monsoon_rows(cmal_ens.subset((cmal_ens.meta["fold_year"] == other).to_numpy()))
    return calibration


def pooled_over_seeds(table: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Sum counts over series and leads within each seed, then average over seeds (spread across seeds kept)."""
    per_seed = table.groupby(["model", "seed", *keys], dropna=False)[["n", "covered", "width_sum_cfs"]].sum().reset_index()
    per_seed["coverage"] = per_seed["covered"] / per_seed["n"]
    per_seed["mean_width_cfs"] = per_seed["width_sum_cfs"] / per_seed["n"]
    return (per_seed.groupby(["model", *keys], dropna=False)
            .agg(n=("n", "first"), coverage=("coverage", "mean"), coverage_seed_sd=("coverage", "std"),
                 mean_width_cfs=("mean_width_cfs", "mean"), seeds=("seed", "nunique")).reset_index())


def coverage_tables(coverage: pd.DataFrame) -> dict[str, pd.DataFrame]:
    coverage = coverage.assign(group=coverage["series"].map(GROUP_OF))
    pooled = pooled_over_seeds(coverage, ["fold_year", "period", "nominal", "subset"]).assign(set="all series")
    outflow = coverage[coverage["series"].str.endswith("_outflow")]
    pooled_outflow = pooled_over_seeds(outflow, ["fold_year", "period", "nominal", "subset"]).assign(set="outflow series")
    by_group = pooled_over_seeds(coverage, ["fold_year", "period", "nominal", "subset", "group"]).rename(columns={"group": "set"})
    return {"coverage_pooled": pd.concat([pooled, pooled_outflow, by_group], ignore_index=True)}


def skill_tables(crps: pd.DataFrame) -> pd.DataFrame:
    """CRPS and CRPS skill against the reference per series, then the mean over the series of each group (seed means)."""
    crps = crps.assign(group=crps["series"].map(GROUP_OF), crpss=lambda t: 1 - t["crps_cfs"] / t["crps_ref_cfs"])
    per_series = crps.groupby(["model", "series", "group", "lead", "fold_year", "period"], as_index=False).agg(
        n=("n", "first"), crps_cfs=("crps_cfs", "mean"), crps_ref_cfs=("crps_ref_cfs", "mean"), crpss=("crpss", "mean"))
    per_series.to_csv(REPORT_DIR / "crps_by_series.csv", index=False)
    return per_series.groupby(["model", "group", "lead", "fold_year", "period"], as_index=False).agg(
        series=("series", "nunique"), crpss=("crpss", "mean"), crps_cfs=("crps_cfs", "mean"))


def category_tables(category: pd.DataFrame, rps: pd.DataFrame) -> pd.DataFrame:
    keys = ["model", "fold_year", "period", "category"]
    per_seed = category.groupby(["seed", *keys])[["n", "events", "brier_sum", "brier_ref_sum"]].sum().reset_index()
    per_seed["brier"] = per_seed["brier_sum"] / per_seed["n"]
    per_seed["brier_reference"] = per_seed["brier_ref_sum"] / per_seed["n"]
    per_seed["brier_skill"] = 1 - per_seed["brier"] / per_seed["brier_reference"]
    table = per_seed.groupby(keys).agg(n=("n", "first"), events=("events", "first"), brier=("brier", "mean"),
                                       brier_reference=("brier_reference", "mean"), brier_skill=("brier_skill", "mean")).reset_index()
    score_keys = ["model", "fold_year", "period"]
    rps_seed = rps.groupby(["seed", *score_keys])[["n", "rps_sum", "rps_ref_sum"]].sum().reset_index()
    rps_seed["rps"] = rps_seed["rps_sum"] / rps_seed["n"]
    rps_seed["rps_reference"] = rps_seed["rps_ref_sum"] / rps_seed["n"]
    rps_table = rps_seed.groupby(score_keys).agg(rps=("rps", "mean"), rps_reference=("rps_reference", "mean")).reset_index()
    rps_table["rpss"] = 1 - rps_table["rps"] / rps_table["rps_reference"]
    rps_table.to_csv(REPORT_DIR / "ranked_probability_score.csv", index=False)
    return table


def bootstrap_event_coverage(events: pd.DataFrame, block_days: int, resamples: int) -> pd.DataFrame:
    """95% block-bootstrap intervals of coverage on days with observed flow at or above Low / Medium ."""
    rows = []
    events = events[events["seed"].isin([-1, 0])]
    for (model, year, period), block in events.groupby(["model", "fold_year", "period"]):
        day = (block["date"] - pd.Timestamp("2020-01-01")).dt.days.to_numpy()
        for subset, chosen in (("ge_low", np.ones(len(block), dtype=bool)), ("ge_medium", (block["o_medium"] == 1).to_numpy())):
            for label in (80, 95):
                if chosen.sum() == 0:
                    continue
                estimate, low, high = block_bootstrap_ratio(day[chosen], block[f"covered_{label}"].to_numpy()[chosen],
                                                           np.ones(chosen.sum()), block_days, resamples)
                rows.append({"model": model, "fold_year": year, "period": period, "subset": subset, "nominal": label, "n": int(chosen.sum()),
                             "coverage": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = ne.sha256_of(dataset)
    assert sha256.startswith("4950843294d9"), "unexpected dataset"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    data_file, tables_file = input_files(dataset)
    data = load_data(data_file)

    epochs, curve = choose_cmal_epochs(data_file, tables_file)
    curve.to_csv(REPORT_DIR / "cmal_validation_curve.csv", index=False)
    print(f"CMAL epochs chosen on supplementary years: {epochs} ({time.perf_counter() - started:.0f}s)", flush=True)

    jobs = [NetworkJob(kind, year, seed, network_config(epochs if kind == "cmal" else CONFIG["network"]["epochs_mse"]),
                       epochs if kind == "cmal" else CONFIG["network"]["epochs_mse"], data_file, tables_file)
            for year in ALL_YEARS for seed in SEEDS for kind in ("cmal", "mse")]
    built = build_network_forecasts(run_in_processes(run_network_job, jobs, WORKERS, "networks"), data)
    print(f"networks done ({time.perf_counter() - started:.0f}s)", flush=True)
    qr, qr_calibration = quantile_forecasts(tables_file)
    reference = reference_forecast(tables_file)
    print(f"baselines done ({time.perf_counter() - started:.0f}s)", flush=True)

    forecasts: list[ProbForecast] = []
    cmal_seeds, mc_seeds = by_seed(built["cmal"]), by_seed(built["mc_dropout"])
    cmal_ens, deep = concatenate(built["cmal_ens"]), concatenate(built["deep_ensemble"])
    forecasts += [reference, qr, deep, cmal_ens, *cmal_seeds.values(), *mc_seeds.values()]
    for name, base in (("cmal_ens", cmal_ens), ("deep_ensemble", deep), ("quantile_regression", qr)):
        forecasts += list(with_adaptive_conformal(base, name).values())
    for seed, forecast in cmal_seeds.items():
        forecasts.append(with_adaptive_conformal(forecast, "cmal")["cmal_agaci"])
    for seed, forecast in mc_seeds.items():
        forecasts.append(with_adaptive_conformal(forecast, "mc_dropout")["mc_dropout_agaci"])
    forecasts.append(with_frozen_split_conformal(qr, qr_calibration, "quantile_regression_cqr_frozen"))
    forecasts.append(with_frozen_split_conformal(cmal_ens, cmal_calibration(cmal_ens), "cmal_ens_frozen_split"))
    print(f"conformal wrappers done: {len(forecasts)} forecast sets ({time.perf_counter() - started:.0f}s)", flush=True)

    # point forecasts for the leaderboard (medians; the E1/E2 columns)
    point = [f.point_frame() for f in forecasts if f.model in ("cmal", "mc_dropout", "deep_ensemble", "quantile_regression", "cmal_ens")]
    point = pd.concat(point, ignore_index=True)
    point.loc[point["model"].isin(["cmal"]), "model"] = "cmal_median"
    point.loc[point["model"].isin(["mc_dropout"]), "model"] = "mc_dropout_median"
    point.loc[point["model"] == "deep_ensemble", "model"] = "deep_ensemble_mean"
    point.loc[point["model"] == "quantile_regression", "model"] = "quantile_regression_median"
    point = point[point["model"] != "cmal_ens"]
    point.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    saved = {f"{f.model}__seed{f.seed}": f.quantiles.astype(np.float32) for f in forecasts if f.model in HEADLINE_MODELS + ["cmal"]}
    np.savez_compressed(RUN_DIR / "quantiles.npz", levels=QUANTILE_LEVELS, **saved)
    cmal_ens.meta.to_csv(RUN_DIR / "quantile_rows.csv.gz", index=False)

    # scores
    reference_rows = row_scores(reference)
    tables: dict[str, list[pd.DataFrame]] = {}
    for forecast in forecasts:
        for name, table in score_forecast(forecast, None if forecast is reference else reference_rows).items():
            tables.setdefault(name, []).append(table)
    tables = {name: pd.concat(parts, ignore_index=True) for name, parts in tables.items()}
    print(f"scored ({time.perf_counter() - started:.0f}s)", flush=True)

    coverage = coverage_tables(tables["coverage"])["coverage_pooled"]
    coverage.to_csv(REPORT_DIR / "coverage_pooled.csv", index=False)
    tables["coverage"].to_csv(REPORT_DIR / "coverage_counts_by_series_lead.csv", index=False)
    intervals = bootstrap_event_coverage(tables["events"], CONFIG["bootstrap"]["block_days"], CONFIG["bootstrap"]["resamples"])
    intervals.to_csv(REPORT_DIR / "coverage_event_days_bootstrap.csv", index=False)
    skill = skill_tables(tables["crps"].dropna(subset=["crps_ref_cfs"]))
    skill.to_csv(REPORT_DIR / "crps_skill_by_group.csv", index=False)
    category = category_tables(tables["category"].dropna(subset=["brier_ref_sum"]), tables["rps"].dropna(subset=["rps_ref_sum"]))
    category.to_csv(REPORT_DIR / "category_brier_scores.csv", index=False)
    pit = tables["pit"].groupby(["model", "fold_year", "period", "group", "pit_bin"], as_index=False)["n"].sum()
    pit.to_csv(REPORT_DIR / "pit_histogram_counts.csv", index=False)
    reliability = tables["reliability"].groupby(["model", "fold_year", "period", "category", "probability_bin"], as_index=False)[
        ["n", "probability_sum", "events"]].sum()
    reliability.to_csv(REPORT_DIR / "reliability_counts.csv", index=False)

    # figures
    figures.coverage_bars(coverage, intervals, HEADLINE_MODELS, REPORT_DIR / "coverage_by_flow_level.png")
    figures.pit_histograms(pit, ["persistence_climatological_spread", "quantile_regression", "mc_dropout", "deep_ensemble", "cmal_ens"],
                           REPORT_DIR / "pit_histograms.png")
    figures.reliability_diagram(reliability, ["quantile_regression", "mc_dropout", "deep_ensemble", "cmal_ens"],
                                REPORT_DIR / "reliability_diagram.png")
    figures.crpss_vs_lead(skill, ["quantile_regression", "mc_dropout", "deep_ensemble", "cmal_ens"], REPORT_DIR / "crpss_vs_lead.png")
    by_name = {(f.model, f.seed): f for f in forecasts}
    figures.interval_hydrographs(by_name[("cmal_ens_agaci", -1)], by_name[("cmal_ens", -1)],
                                 ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                                 REPORT_DIR / "hydrographs_intervals.png")
    figures.rolling_coverage([by_name[(m, -1)] for m in ("cmal_ens", "cmal_ens_frozen_split", "cmal_ens_agaci")],
                             REPORT_DIR / "rolling_coverage_80.png")
    scores_point = ne.score_frame(pd.concat([by_name[("cmal_ens", -1)].point_frame().assign(model="cmal_ens_median"),
                                             ne.read_reference_frame("E1").query("model == 'ridge'")]), ne.GROUP_OF)
    scores_point.to_csv(REPORT_DIR / "point_scores_by_series.csv", index=False)
    reporting.skill_vs_lead(scores_point, REPORT_DIR / "point_skill_vs_lead.png", ["ridge", "cmal_ens_median"])

    for (model, year), part in coverage[(coverage["set"] == "outflow series") & (coverage["period"] == "monsoon")].groupby(["model", "fold_year"]):
        metrics = {f"coverage{int(r.nominal)}_{r.subset}": r.coverage for r in part.itertuples()}
        log_run("E6", f"{model}_{year}", {"model": model, "fold_year": year, "cmal_epochs": epochs}, metrics, sha256)
    print(f"E6 finished in {time.perf_counter() - started:.0f}s; CMAL epochs {epochs}")


if __name__ == "__main__":
    main()
