"""Run E7: the state-updating ladder (plan E7). Run from apps/backend: python -m scripts.run_experiment_e7

Rungs (all scored at leads 1-3; leads 4-7 only for the fade curve):
  open loop -> autoregressive ridge (E1) -> state update (two kinds) -> graph residual propagation.
Reads only the frozen dataset and the E1 and E2 forecasts. Writes forecasts to experiments/runs/E7/ and
tables and figures to experiments/reports/E7/.
"""

import time
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from app.forecast import assimilation_figures as figures
from app.forecast import assimilation_gain as gain
from app.forecast import neural_experiment as ne
from app.forecast import reporting
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, category_table, forecast_frame, score_frame
from app.forecast.folds import PRIMARY_TEST_YEARS
from app.forecast.panel import build_views, load_panel
from app.forecast.state_update_experiment import run_year
from app.forecast.tabular import DEFAULT_GROUPS, build_table
from app.forecast.targets import TARGETS
from app.forecast.tracking import log_run

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E7.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E7"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E7"
WORKERS = 3
GROUP_OF = {target.key: target.group for target in TARGETS}
NODE_OF = {target.key: target.node_id for target in TARGETS}
CASCADE = ["tarbela_outflow", "jinnah_outflow", "chashma_outflow"]
RUNGS = ["e7_open_loop", "e7_autoregressive_ridge", "e7_state_gain_decay", "e7_state_kalman",
         "e7_graph_only", "e7_state_plus_graph"]
RIDGE, HYBRID = "e7_autoregressive_ridge", "e7_autoregressive_hybrid_e2"


def autoregressive_ridge(views, years, leads) -> pd.DataFrame:
    tables = {}
    for target in TARGETS:
        table = build_table(views, target, DEFAULT_GROUPS)
        for lead in leads:
            if f"obs_h{lead}_cfs" not in table:
                table[f"obs_h{lead}_cfs"] = views[target.variable].observed[target.node_id].shift(-(lead - 1)).reindex(table.index)
        tables[target.key] = table
    spec = ModelSpec(RIDGE, lambda alpha: Ridge(alpha), CONFIG["ridge"]["alpha_grid"])
    return forecast_frame(spec, tables, years, leads).drop(columns="parameter").assign(seed=0)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    sha256 = ne.sha256_of(dataset)
    years, scored, fade = CONFIG["folds"]["test_years"], CONFIG["folds"]["scored_leads"], CONFIG["folds"]["fade_leads"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(run_year, [str(dataset)] * len(years), [CONFIG] * len(years), years, [fade] * len(years)))
    ladder = pd.concat([frame for frame, _ in results], ignore_index=True)
    parameters = pd.concat([table for _, table in results], ignore_index=True)
    parameters.to_csv(REPORT_DIR / "fitted_parameters.csv", index=False)
    print(f"ladder done at {time.perf_counter() - started:.0f}s", flush=True)

    views = build_views(load_panel(dataset))
    ridge = autoregressive_ridge(views, years, fade)
    e1 = ne.read_reference_frame("E1")
    check = ridge[ridge["lead"] <= 3].merge(e1[e1["model"] == "ridge"], on=gain.KEYS, suffixes=("", "_e1"))
    print("max |ridge here - ridge E1| (cfs):", float((check["pred"] - check["pred_e1"]).abs().max()))
    e2 = ne.read_reference_frame("E2")
    hybrid = ne.ensemble_frame(e2[e2["model"] == "hybrid_ridge_plus_residual"]).assign(model=HYBRID, seed=0)
    climatology = e1[e1["model"] == "climatology"]

    everything = pd.concat([ladder, ridge, hybrid], ignore_index=True)
    core = ["e7_open_loop", RIDGE, "e7_state_gain_decay", "e7_state_kalman", "e7_persistence"]
    everything = gain.restrict_to_common_days(everything, core)          # every rung scored on the same days
    columns = ["date", "series", "lead", "fold_year", "model", "seed", "obs", "base", "pred"]
    everything[everything["lead"] <= 3][columns].to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    everything[columns].to_csv(RUN_DIR / "fade_forecasts_leads1to7.csv.gz", index=False)
    frame = everything[everything["lead"] <= 3]

    # tables
    gains_all_leads = gain.gain_table(everything, GROUP_OF)
    gains_all_leads.to_csv(REPORT_DIR / "gain_by_series_leads1to7.csv", index=False)
    gains = gains_all_leads[gains_all_leads["lead"] <= 3]
    gains.to_csv(REPORT_DIR / "gain_by_series.csv", index=False)
    gain.gain_table(everything, GROUP_OF, "all").query("lead <= 3").to_csv(REPORT_DIR / "gain_by_series_all_year.csv", index=False)
    fade = gain.fade_by_group(gains_all_leads)
    fade.to_csv(REPORT_DIR / "fade_by_group.csv", index=False)
    cascade = gain.fade_along_cascade(gains_all_leads, CASCADE)
    cascade.to_csv(REPORT_DIR / "fade_along_cascade.csv", index=False)
    monitor = gain.open_loop_monitor(frame, climatology)
    monitor.to_csv(REPORT_DIR / "open_loop_skill.csv", index=False)
    effect = gain.graph_effect(everything, ["jinnah_outflow", "chashma_outflow"], CONFIG["bootstrap"]["resamples"],
                               CONFIG["bootstrap"]["block_days"])
    effect.to_csv(REPORT_DIR / "graph_effect_vs_state_update.csv", index=False)
    scores = score_frame(frame, GROUP_OF)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    intervals = reporting.pnse_confidence_intervals(frame, RUNGS, CONFIG["bootstrap"]["resamples"])
    intervals.to_csv(REPORT_DIR / "pnse_confidence_intervals.csv", index=False)
    primary = frame[frame["fold_year"].isin(PRIMARY_TEST_YEARS)]
    categories = category_table(primary[primary["model"].isin(RUNGS)], NODE_OF, "low")
    categories.to_csv(REPORT_DIR / "categorical_scores_low.csv", index=False)

    # figures
    shown = ["e7_open_loop", RIDGE, "e7_state_gain_decay", "e7_state_plus_graph"]
    reporting.skill_vs_lead(scores, REPORT_DIR / "skill_vs_lead.png", shown)
    reporting.delta_heatmap(scores, "e7_state_gain_decay", REPORT_DIR / "heatmap_state_update.png")
    reporting.hydrographs(frame, REPORT_DIR / "hydrographs.png",
                          ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                          ["e7_open_loop", RIDGE, "e7_state_gain_decay"])
    reporting.performance_diagram(categories[categories["model"].isin(shown)], REPORT_DIR / "performance_diagram_low.png", "FFC Low")
    figures.gain_fade_by_cascade(gains_all_leads, REPORT_DIR / "gain_fade_cascade.png", CASCADE,
                                 {"e7_state_gain_decay": "-", "e7_state_plus_graph": "--"})
    bars = effect[effect["lead"] == 3].assign(label=lambda d: d["series"] + " " + d["fold_year"].astype(str)).rename(
        columns={"delta_pnse": "estimate", "ci_low": "low", "ci_high": "high"})
    bars = bars[bars["fold_year"].isin(PRIMARY_TEST_YEARS)]
    reporting.interval_bars(bars, REPORT_DIR / "graph_effect_lead3.png",
                            "Change in persistence-NSE from graph propagation, lead 3 (95% block bootstrap)")
    monitors = {year: gain.rolling_monitor(frame[frame["fold_year"] == year], "jinnah_outflow", 2, "e7_state_gain_decay")
                for year in PRIMARY_TEST_YEARS}
    figures.rolling_monitor_plot(monitors, REPORT_DIR / "open_loop_monitor_jinnah.png", "jinnah_outflow", 2)

    for (model, year), part in gains[gains["fold_year"].isin(PRIMARY_TEST_YEARS)].groupby(["model", "fold_year"]):
        log_run("E7", f"{model}_{year}", {"model": model, "fold_year": year},
                {f"pnse_{row.series}_lead{row.lead}": row.pnse for row in part.itertuples()}, sha256)
    print(f"E7 finished in {time.perf_counter() - started:.0f}s; dataset {sha256[:12]}")


if __name__ == "__main__":
    main()
