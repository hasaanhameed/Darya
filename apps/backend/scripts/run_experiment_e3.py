"""Run E3: graph ablation (plan E3). Run from apps/backend: python -m scripts.run_experiment_e3"""

import time
import tomllib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from app.forecast import neural_experiment as ne
from app.forecast import reporting
from app.forecast.neural_models import NetConfig
from app.forecast.sequence_data import BASE_CHANNELS

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = tomllib.loads((BACKEND_DIR / "experiments" / "configs" / "E3.toml").read_text())
REPORT_DIR = BACKEND_DIR / "experiments" / "reports" / "E3"
RUN_DIR = BACKEND_DIR / "experiments" / "runs" / "E3"


def base_config(family: str) -> NetConfig:
    n = CONFIG["network"]
    common = dict(hidden=n["hidden"], dropout=n["dropout"], weight_decay=n["weight_decay"],
                  learning_rate=n["learning_rate"], hide_probability=0.0)
    if family == "hybrid":
        return NetConfig(**common, epochs=n["epochs_hybrid"], use_ridge_offset=True)
    return NetConfig(**common, epochs=n["epochs_pure"])


def graph_arms(family: str) -> dict[str, NetConfig]:
    base = base_config(family)
    arms = {"none": base}
    for depth in (1, 2, 3, 4):
        arms[f"directed_d{depth}"] = replace(base, graph="directed", depth=depth)
    for depth in (1, 2):
        arms[f"reach_d{depth}"] = replace(base, graph="reach", depth=depth)
    arms["reversed_d2"] = replace(base, graph="reversed", depth=2)
    arms["learned_d2"] = replace(base, graph="learned", depth=2)
    arms["directed_d2_upstream_flows_hidden"] = replace(base, graph="directed", depth=2, messages_from_flows=False)
    arms["reach_d1_upstream_flows_hidden"] = replace(base, graph="reach", depth=1, messages_from_flows=False)
    return {f"{family}_{name}": config for name, config in arms.items()}


def random_arms(family: str) -> dict[str, NetConfig]:
    base = base_config(family)
    return {f"{family}_random_d2_g{g}": replace(base, graph="random", depth=2, rewire_seed=g)
            for g in range(CONFIG["folds"]["random_graphs"])}


def main() -> None:
    started = time.perf_counter()
    dataset = REPO_ROOT / CONFIG["dataset"]["file"]
    files = ne.prepare_files(dataset, 30, BASE_CHANNELS, "data30")
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    years = tuple(CONFIG["folds"]["test_years"])
    frames = []
    blocks = []
    for family, seeds in (("pure", CONFIG["folds"]["seeds_pure"]), ("hybrid", CONFIG["folds"]["seeds_hybrid"])):
        blocks += [(f"{family}_graphs", graph_arms(family), tuple(seeds)), (f"{family}_random", random_arms(family), (0,))]
    for name, arms, seeds in blocks:   # each block is saved, so a crash only repeats the block that was running
        part_file = RUN_DIR / f"part_{name}.csv.gz"
        if part_file.exists():
            frames.append(pd.read_csv(part_file, parse_dates=["date"]))
            continue
        part = ne.run_arms(arms, files, years, seeds, workers=4, label=f"E3 {name}")
        part.to_csv(part_file, index=False)
        frames.append(part)
    frame = pd.concat(frames, ignore_index=True)
    frame.to_csv(RUN_DIR / "forecasts.csv.gz", index=False)
    summary = ne.seed_summary(frame)
    summary.to_csv(REPORT_DIR / "scores_by_series_seed_mean.csv", index=False)
    ne.group_table(summary).to_csv(REPORT_DIR / "scores_by_group.csv", index=False)

    # Each arm against the same family's isolated-nodes arm and against ridge (lead 2), with block bootstrap
    reference = ne.read_reference_frame("E1")
    rows = []
    for family in ("pure", "hybrid"):
        none_frame = ne.ensemble_frame(frame[frame["model"] == f"{family}_none"])
        for arm in sorted(a for a in frame["model"].unique() if a.startswith(family) and a != f"{family}_none"):
            rows.append(ne.delta_vs_reference(frame, arm, none_frame, f"{family}_none").assign(against="isolated_nodes"))
            rows.append(ne.delta_vs_reference(frame, arm, reference, "ridge").assign(against="ridge"))
    deltas = pd.concat(rows, ignore_index=True)
    deltas.to_csv(REPORT_DIR / "delta_by_arm_lead2.csv", index=False)

    # Paired Wilcoxon over series x year: arm minus isolated nodes, persistence-NSE averaged over leads (monsoon)
    monsoon = summary[summary["period"] == "monsoon"]
    mean_pnse = monsoon.groupby(["model", "series", "group", "fold_year"])["pnse_mean"].mean().reset_index()
    tests = []
    for family in ("pure", "hybrid"):
        none = mean_pnse[mean_pnse["model"] == f"{family}_none"].set_index(["series", "fold_year"])["pnse_mean"]
        for arm in sorted(a for a in mean_pnse["model"].unique() if a.startswith(family)):
            if arm == f"{family}_none":
                continue
            this = mean_pnse[mean_pnse["model"] == arm].set_index(["series", "fold_year"])
            difference = (this["pnse_mean"] - none).dropna()
            for label, mask in (("all series", slice(None)), ("main stem", this["group"] == "main_stem")):
                part = difference[mask] if not isinstance(mask, slice) else difference
                part = part[part.index.isin(this.index)]
                p_value = stats.wilcoxon(part).pvalue if len(part) >= 6 and (part != 0).any() else np.nan
                tests.append({"family": family, "arm": arm, "subset": label, "pairs": len(part),
                              "mean_change_pnse": part.mean(), "wilcoxon_p": p_value})
    pd.DataFrame(tests).to_csv(REPORT_DIR / "wilcoxon_vs_isolated.csv", index=False)

    # Figures: depth curve and arm bars (main stem, lead 2)
    import matplotlib.pyplot as plt
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for axis, family in zip(axes, ("pure", "hybrid")):
        for year, style in ((2022, "-"), (2025, "--")):
            values = [monsoon[(monsoon["model"] == f"{family}_{name}") & (monsoon["group"] == "main_stem")
                              & (monsoon["fold_year"] == year) & (monsoon["lead"] == 2)]["pnse_mean"].median()
                      for name in ["none", "directed_d1", "directed_d2", "directed_d3", "directed_d4"]]
            axis.plot(range(5), values, style, marker="o", label=f"{year}")
        axis.set_xticks(range(5), ["no edges", "1 hop", "2 hops", "3 hops", "4 hops"])
        axis.set_title(f"{family} family, main stem, lead 2")
        axis.set_ylabel("Persistence-NSE (median)")
    axes[0].legend()
    reporting.save(figure, REPORT_DIR / "depth_curve.png")
    for family in ("pure", "hybrid"):
        bars = deltas[(deltas["against"] == "isolated_nodes") & deltas["arm"].str.startswith(family)
                      & deltas["series"].isin(["jinnah_outflow", "chashma_outflow"])]
        bars = bars.groupby("arm")[["delta_pnse", "ci_low", "ci_high"]].mean().reset_index()
        bars = bars.rename(columns={"arm": "label", "delta_pnse": "estimate", "ci_low": "low", "ci_high": "high"})
        reporting.interval_bars(bars, REPORT_DIR / f"arms_vs_isolated_{family}_main_stem.png",
                                f"{family}: change in persistence-NSE vs isolated nodes, lead 2 (main stem mean)")
    print(f"E3 finished in {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
