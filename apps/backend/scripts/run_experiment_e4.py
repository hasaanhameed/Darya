"""Run E4: rainfall inputs and leakage tiers (plan E4). Run from apps/backend: python -m scripts.run_experiment_e4

Tier (i): no future rain (the real, honest setting). Tier (iii): observed rain on days T..T+2, a labelled
perfect-forecast UPPER BOUND, never a headline. Tier (ii), archived rain forecasts, has no data here.
"""

import time
import tomllib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import neural_experiment as ne
from app.forecast import reporting
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame
from app.forecast.neural_models import NetConfig
from app.forecast.panel import build_views, load_panel
from app.forecast.sequence_data import BASE_CHANNELS, SATELLITE_CHANNELS
from app.forecast.tabular import build_table
from app.forecast.targets import TARGETS, ancestors

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E4.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E4"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E4"
BASE_GROUPS = {"own", "dam", "upstream", "season"}
RIDGE_ARMS = {
    "ridge_no_rain": BASE_GROUPS,
    "ridge_rain": BASE_GROUPS | {"rain"},
    "ridge_glofas": BASE_GROUPS | {"glofas"},
    "ridge_satellite": BASE_GROUPS | {"satellite"},
    "ridge_rain_glofas_satellite": BASE_GROUPS | {"rain", "glofas", "satellite"},
}


def add_oracle_future_rain(table: pd.DataFrame, views, target) -> pd.DataFrame:
    """ORACLE columns: observed catchment rain on days T, T+1, T+2 for the node and its upstream nodes (not known at issue)."""
    rain = views["catchment_rainfall_mm"].observed
    columns = {}
    for node in [target.node_id, *ancestors(target.node_id)]:
        columns[f"{node}_oracle_future_rain_sum"] = sum(rain[node].shift(-d) for d in range(3)).reindex(table.index)
    return table.assign(**columns)


def nn_arms() -> dict[str, NetConfig]:
    n = CONFIG["network"]
    base = NetConfig(hidden=n["hidden"], dropout=n["dropout"], weight_decay=n["weight_decay"],
                     learning_rate=n["learning_rate"], epochs=n["epochs"], hide_probability=0.0, use_ridge_offset=True)
    rains = ("catchment_rainfall_mm", "local_rainfall_mm")
    return {
        "hybrid_no_rain_no_glofas": replace(base, drop_channels=(*rains, "discharge_m3s")),
        "hybrid_no_rain": replace(base, drop_channels=rains),
        "hybrid_incremental_rain": replace(base, drop_channels=("catchment_rainfall_mm",)),
        "hybrid_total_catchment_rain": replace(base, drop_channels=("local_rainfall_mm",)),
        "hybrid_all_inputs": base,
        "hybrid_plus_satellite": replace(base, extra=(("data", "data_sat"),)),
    }


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    years = list(CONFIG["folds"]["test_years"])
    views = build_views(load_panel(dataset))
    grid = CONFIG["ridge"]["alpha_grid"]

    frames = []
    for name, groups in RIDGE_ARMS.items():
        tables = {t.key: build_table(views, t, groups) for t in TARGETS}
        frames.append(forecast_frame(ModelSpec(name, lambda a: Ridge(a), grid), tables, years).assign(seed=0))
    oracle_tables = {t.key: add_oracle_future_rain(build_table(views, t, BASE_GROUPS | {"rain"}), views, t) for t in TARGETS}
    frames.append(forecast_frame(ModelSpec("ridge_rain_ORACLE_future_rain", lambda a: Ridge(a), grid),
                                 oracle_tables, years).assign(seed=0))
    ridge_frame = pd.concat(frames, ignore_index=True).drop(columns=["parameter"])

    files = ne.prepare_files(dataset, 30, BASE_CHANNELS, "data30")
    files["data_sat"] = ne.prepare_files(dataset, 30, [*BASE_CHANNELS, *SATELLITE_CHANNELS], "data30_sat")["data"]
    network_frame = ne.run_arms(nn_arms(), files, tuple(years), tuple(CONFIG["folds"]["seeds"]), label="E4")
    frame = pd.concat([ridge_frame, network_frame], ignore_index=True)
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)

    summary = ne.seed_summary(frame)
    summary.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    table = ne.group_table(summary)
    table.to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    # Gain from rain: each arm minus its no-rain reference, per series and lead (monsoon persistence-NSE)
    monsoon = summary[summary["period"] == "monsoon"]
    pairs = [("ridge_rain", "ridge_no_rain"), ("ridge_glofas", "ridge_no_rain"), ("ridge_satellite", "ridge_no_rain"),
             ("ridge_rain_glofas_satellite", "ridge_no_rain"), ("ridge_rain_ORACLE_future_rain", "ridge_no_rain"),
             ("hybrid_all_inputs", "hybrid_no_rain_no_glofas"), ("hybrid_no_rain", "hybrid_no_rain_no_glofas"),
             ("hybrid_incremental_rain", "hybrid_no_rain"), ("hybrid_total_catchment_rain", "hybrid_no_rain"),
             ("hybrid_plus_satellite", "hybrid_all_inputs")]
    gains = []
    for arm, reference in pairs:
        left = monsoon[monsoon["model"] == arm].set_index(["series", "group", "fold_year", "lead"])["pnse_mean"]
        right = monsoon[monsoon["model"] == reference].set_index(["series", "group", "fold_year", "lead"])["pnse_mean"]
        change = (left - right).dropna().rename("gain_pnse").reset_index()
        gains.append(change.assign(arm=arm, reference=reference))
    gains = pd.concat(gains, ignore_index=True)
    gains.to_csv(REPORT_DIR / "gain_from_inputs.csv", index=False)
    by_group = gains.groupby(["arm", "reference", "group", "fold_year"])["gain_pnse"].mean().unstack("fold_year").round(3)
    by_group.to_csv(REPORT_DIR / "gain_by_group.csv")

    # Intervals for the main ridge comparisons at lead 2 (block bootstrap), against the no-rain ridge
    reference_frame = frame[frame["model"] == "ridge_no_rain"]
    intervals = pd.concat([ne.delta_vs_reference(frame, arm, reference_frame, "ridge_no_rain")
                           for arm in ("ridge_rain", "ridge_glofas", "ridge_satellite", "ridge_rain_ORACLE_future_rain")])
    intervals.to_csv(REPORT_DIR / "ridge_gain_intervals_lead2.csv", index=False)

    import matplotlib.pyplot as plt
    figure, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    ridge_names = list(RIDGE_ARMS) + ["ridge_rain_ORACLE_future_rain"]
    for axis, group in zip(axes, reporting.GROUP_ORDER):
        for year, style in ((2022, "-"), (2025, "--")):
            values = [monsoon[(monsoon["model"] == m) & (monsoon["group"] == group) & (monsoon["fold_year"] == year)
                              & (monsoon["lead"] == 2)]["pnse_mean"].median() for m in ridge_names]
            axis.plot(range(len(ridge_names)), values, style, marker="o", label=str(year))
        axis.set_xticks(range(len(ridge_names)), [m.replace("ridge_", "").replace("_", "\n") for m in ridge_names], fontsize=6)
        axis.set_title(f"{group.replace('_', ' ')}, lead 2")
    axes[0].set_ylabel("Persistence-NSE (median over series)")
    axes[0].legend()
    reporting.save(figure, REPORT_DIR / "ridge_input_ablation_lead2.png")
    bars = intervals.assign(label=lambda d: d["arm"].str.replace("ridge_", "") + " " + d["series"] + " " + d["fold_year"].astype(str))
    bars = bars[bars["series"].isin(["jinnah_outflow", "chashma_outflow", "tarbela_inflow", "mangla_inflow"])]
    reporting.interval_bars(bars.rename(columns={"delta_pnse": "estimate", "ci_low": "low", "ci_high": "high"})
                            .sort_values("label"), REPORT_DIR / "ridge_gain_intervals_lead2.png",
                            "Change in persistence-NSE vs ridge without rain, lead 2 (95% block bootstrap)")
    print(f"E4 finished in {time.perf_counter() - started:.0f}s")
    print(by_group.to_string())


if __name__ == "__main__":
    main()
