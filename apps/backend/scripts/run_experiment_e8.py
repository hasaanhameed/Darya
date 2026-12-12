"""Run E8: the regulation-aware routing network and its ablations (plan E8). Run from apps/backend:
    python -m scripts.run_experiment_e8
"""

import json
import time
import tomllib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from app.forecast import metrics, reporting
from app.forecast import neural_experiment as ne
from app.forecast.baselines import Ridge
from app.forecast.evaluation import ModelSpec, forecast_frame, score_frame
from app.forecast.folds import ALL_FOLD_YEARS
from app.forecast.panel import build_views, load_panel
from app.forecast.routing_model import (RoutingConfig, build_routing_data, fit_and_predict, fit_network, forecast_with,
                                        interpretable_parameters)
from app.forecast.targets import TARGETS

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E8.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E8"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E8"


def arms() -> dict[str, RoutingConfig]:
    r = CONFIG["routing"]
    base = RoutingConfig(steps=r["steps"], learning_rate=r["learning_rate"], weight_decay=r["weight_decay"],
                         gate_penalty=r["gate_penalty"], lateral=r["lateral_default"])
    return {
        "routing_learned_operator": base,
        "routing_i_no_operator_passthrough": replace(base, operator="passthrough"),
        "routing_i_no_operator_hold": replace(base, operator="hold"),
        "routing_ii_oracle_operator_ORACLE": replace(base, operator="oracle"),
        "routing_iv_learned_then_true_release_ORACLE": replace(base, test_operator="oracle"),
        "routing_with_lateral_inflow": replace(base, lateral=True),
        "routing_no_residual": replace(base, residual=False),
        "routing_no_error_correction": replace(base, error_correction=False),
        "routing_bare_physics": replace(base, residual=False, error_correction=False, lateral=False),
    }


def mass_balance(frame: pd.DataFrame) -> pd.DataFrame:
    """Monsoon volume error (%) of the forecast at the main-stem series: sum of forecast flow against sum observed."""
    rows = []
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9])]
    for (model, series, lead, year), block in monsoon.groupby(["model", "series", "lead", "fold_year"]):
        rows.append({"model": model, "series": series, "lead": lead, "fold_year": year,
                     "volume_error_pct": 100 * (block["pred"].sum() - block["obs"].sum()) / block["obs"].sum()})
    return pd.DataFrame(rows)


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    views = build_views(load_panel(dataset))
    data = build_routing_data(views)
    years = list(CONFIG["folds"]["test_years"])

    frames = []
    for name, config in arms().items():
        for year in ALL_FOLD_YEARS:
            frames.append(fit_and_predict(data, config, year, seed=0).assign(model=name))
        print(f"{name} done at {time.perf_counter() - started:.0f}s", flush=True)
    frame = pd.concat(frames, ignore_index=True)
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    scores = score_frame(frame, ne.GROUP_OF)
    scores.to_csv(REPORT_DIR / "scores_by_series.csv", index=False)
    group = scores[scores["period"] == "monsoon"].groupby(["model", "group", "fold_year", "lead"])["pnse"].median().unstack("lead")
    group.reset_index().to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    reference = ne.read_reference_frame("E1")
    hybrid_reference = pd.read_csv(BACKEND_DIR / "experiments" / "runs" / "E2" / "forecasts.csv.gz", parse_dates=["date"])
    hybrid = ne.ensemble_frame(hybrid_reference[hybrid_reference["model"] == "hybrid_ridge_plus_residual"])
    deltas = pd.concat([ne.delta_vs_reference(frame.assign(seed=0), arm, reference, "ridge").assign(against="ridge")
                        for arm in arms()] +
                       [ne.delta_vs_reference(frame.assign(seed=0), arm, hybrid, "hybrid_ridge_plus_residual")
                        .assign(against="hybrid") for arm in ("routing_learned_operator",)], ignore_index=True)
    deltas.to_csv(REPORT_DIR / "delta_vs_references_lead2.csv", index=False)

    mass_balance(frame[frame["fold_year"].isin(years)]).to_csv(REPORT_DIR / "monsoon_volume_error.csv", index=False)
    peaks = []
    monsoon = frame[frame["date"].dt.month.isin([7, 8, 9]) & frame["fold_year"].isin(years)]
    for (model, series, lead, year), block in monsoon.groupby(["model", "series", "lead", "fold_year"]):
        peaks += [{"model": model, "series": series, "lead": lead, "fold_year": year, **row}
                  for row in metrics.monsoon_peak_errors(block)]
    pd.DataFrame(peaks).to_csv(REPORT_DIR / "monsoon_peaks.csv", index=False)

    # Learned physical parameters (final fit on the 2023, 2024, 2026 years plus the other years, 2022 held out)
    parameters = {}
    for year in years:
        net, _ = fit_network(data, arms()["routing_learned_operator"], [year])
        parameters[str(year)] = interpretable_parameters(net)
    (REPORT_DIR / "learned_edge_parameters.json").write_text(json.dumps(parameters, indent=2))

    # What-if: scale the upstream (Tarbela and Warsak) flows the model sees, and read the Jinnah and Chashma forecast
    rows_out = []
    ridge_spec = ModelSpec("ridge", lambda a: Ridge(a), [10.0])
    for year in years:
        net, stats = fit_network(data, arms()["routing_learned_operator"], [year])
        test_rows = data.dates.get_indexer(data.dates[(data.dates.year == year) & data.dates.month.isin([7, 8, 9])])
        for scale in CONFIG["what_if"]["scales"]:
            net.config = replace(net.config, scale_inputs=scale)
            forecast = forecast_with(net, data, stats, test_rows, "learned")
            for key in ("jinnah_outflow", "chashma_outflow"):
                number = [t.key for t in TARGETS].index(key)
                rows_out.append({"model": "routing", "year": year, "scale": scale, "series": key,
                                 "mean_forecast_cfs": float(forecast[:, number, 1].mean())})
    pd.DataFrame(rows_out).to_csv(REPORT_DIR / "what_if_upstream_scale.csv", index=False)

    # Figures
    combined = pd.concat([ne.ensemble_frame(frame.assign(seed=0)), reference[reference["model"].isin(["ridge", "persistence"])]],
                         ignore_index=True)
    all_scores = score_frame(combined, ne.GROUP_OF)
    reporting.skill_vs_lead(all_scores, REPORT_DIR / "skill_vs_lead.png",
                            ["ridge", "routing_learned_operator", "routing_i_no_operator_passthrough", "routing_no_residual"])
    reporting.delta_heatmap(all_scores, "routing_learned_operator", REPORT_DIR / "heatmap_routing.png")
    reporting.hydrographs(combined, REPORT_DIR / "hydrographs.png",
                          ["tarbela_inflow", "mangla_outflow", "jinnah_outflow", "chashma_outflow"],
                          ["ridge", "routing_learned_operator"])
    import matplotlib.pyplot as plt
    what_if = pd.DataFrame(rows_out)
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for axis, key in zip(axes, ("jinnah_outflow", "chashma_outflow")):
        for year, style in ((2022, "-"), (2025, "--")):
            part = what_if[(what_if["series"] == key) & (what_if["year"] == year)]
            axis.plot(part["scale"], part["mean_forecast_cfs"] / 1000, style, marker="o", label=str(year))
        axis.set_title(f"{key}, lead 2")
        axis.set_xlabel("Upstream (Tarbela, Warsak) flows multiplied by")
        axis.set_ylabel("Mean monsoon forecast (thousand cfs)")
    axes[0].legend()
    reporting.save(figure, REPORT_DIR / "what_if_upstream_scale.png")
    bars = deltas[deltas["against"] == "ridge"].assign(label=lambda d: d["arm"].str.replace("routing_", "") + " " + d["series"] + " " + d["fold_year"].astype(str))
    bars = bars[bars["arm"] == "routing_learned_operator"].rename(columns={"delta_pnse": "estimate", "ci_low": "low", "ci_high": "high"})
    reporting.interval_bars(bars.sort_values("label"), REPORT_DIR / "learned_operator_vs_ridge_lead2.png",
                            "Routing network minus ridge, persistence-NSE at lead 2 (95% block bootstrap)")
    print(f"E8 finished in {time.perf_counter() - started:.0f}s")
    print(group.round(2).loc[["routing_learned_operator"]].to_string())


if __name__ == "__main__":
    main()
