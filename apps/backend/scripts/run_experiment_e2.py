"""Run E2: non-graph neural baselines (plan E2). Run from apps/backend: python -m scripts.run_experiment_e2"""

import time
import tomllib
from dataclasses import replace
from pathlib import Path

import pandas as pd

from app.forecast import neural_experiment as ne
from app.forecast import reporting
from app.forecast.neural_models import NetConfig
from app.forecast.sequence_data import BASE_CHANNELS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E2.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E2"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E2"


def arms() -> dict[str, NetConfig]:
    n = CONFIG["network"]
    pure = NetConfig(hidden=n["hidden"], dropout=n["dropout"], weight_decay=n["weight_decay"],
                     learning_rate=n["learning_rate"], epochs=n["epochs_pure"], hide_probability=0.0, linear_skip=True)
    return {
        "e2b_own_history_only": replace(pure, skip_upstream=False),
        "e2a_upstream_plain_inputs": pure,
        "e2a_upstream_hidden_concat": replace(pure, graph="concat"),
        "e2c_hide_50pct_of_past_obs": replace(pure, hide_probability=0.5),
        "e2c_no_flow_inputs": replace(pure, use_flow_channels=False),
        "e2a_window_60_days": replace(pure, window_days=60, extra=(("data", "data60"),)),
        "hybrid_ridge_plus_residual": NetConfig(hidden=n["hidden"], dropout=n["dropout"], weight_decay=n["weight_decay"],
                                                learning_rate=n["learning_rate"], epochs=n["epochs_hybrid"],
                                                hide_probability=0.0, use_ridge_offset=True),
    }


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    files = ne.prepare_files(dataset, 30, BASE_CHANNELS, "data30")
    files["data60"] = ne.prepare_files(dataset, 60, BASE_CHANNELS, "data60")["data"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    frame = ne.run_arms(arms(), files, tuple(CONFIG["folds"]["test_years"]), tuple(CONFIG["folds"]["seeds"]), label="E2")
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    summary = ne.seed_summary(frame)
    summary.to_csv(REPORT_DIR / "scores_by_series_seed_mean.csv", index=False)
    table = ne.group_table(summary)
    table.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)
    reference = ne.read_reference_frame("E1")
    deltas = pd.concat([ne.delta_vs_reference(frame, arm, reference) for arm in arms()], ignore_index=True)
    deltas.to_csv(REPORT_DIR / "delta_vs_ridge_lead2.csv", index=False)
    # figures
    ensembles = ne.ensemble_frame(frame)
    combined = pd.concat([ensembles, reference[reference["model"].isin(["ridge", "persistence"])]], ignore_index=True)
    scores = ne.score_frame(combined, ne.GROUP_OF)
    scores.to_csv(REPORT_DIR / "scores_by_series_ensemble.csv", index=False)
    models = ["ridge", "e2a_upstream_plain_inputs", "hybrid_ridge_plus_residual"]
    reporting.skill_vs_lead(scores, REPORT_DIR / "skill_vs_lead.png", models)
    reporting.delta_heatmap(scores, "hybrid_ridge_plus_residual", REPORT_DIR / "heatmap_hybrid.png")
    reporting.hydrographs(combined, REPORT_DIR / "hydrographs.png",
                          ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                          ["ridge", "e2a_upstream_plain_inputs", "hybrid_ridge_plus_residual"])
    for arm in ("e2a_upstream_plain_inputs", "hybrid_ridge_plus_residual"):
        bars = deltas[deltas["arm"] == arm].assign(label=lambda d: d["series"] + " " + d["fold_year"].astype(str)).rename(
            columns={"delta_pnse": "estimate", "ci_low": "low", "ci_high": "high"})
        reporting.interval_bars(bars.sort_values("label"), REPORT_DIR / f"delta_vs_ridge_{arm}.png",
                                f"{arm}: change in persistence-NSE vs ridge, lead 2 (95% block bootstrap)")
    sha = ne.sha256_of(dataset)
    for row in table.itertuples():
        log_run("E2", f"{row.model}_{row.fold_year}", {"arm": row.model, "fold_year": row.fold_year},
                {f"pnse_{row.group}_lead{lead}": getattr(row, f"lead{lead}") for lead in (1, 2, 3)}, sha)
    print(f"E2 finished in {time.perf_counter() - started:.0f}s")
    print(table.round(2).to_string())


if __name__ == "__main__":
    main()
