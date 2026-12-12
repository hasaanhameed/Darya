"""Scores of the E7 ladder: the assimilation gain and how fast it fades (nothing here fits anything).

Forecast frames have the columns of metrics.py plus `model`, `fold_year`. Definitions used in the report:

    skill_vs_open_loop       1 - SSE(rung) / SSE(open loop): the share of the open-loop error that the rung removes.
                             This is the *assimilation gain*. 0 means no gain, 1 means a perfect forecast.
    pnse                     persistence-NSE, 1 - SSE(rung) / SSE(persistence): the headline score of the plan.
    pnse_gain_vs_open_loop   pnse(rung) - pnse(open loop).
    rmse_reduction_*_pct     100 * (1 - RMSE(rung) / RMSE(reference)), the reference being the open loop or persistence.
"""

import numpy as np
import pandas as pd

from app.forecast import folds, metrics

KEYS = ["series", "lead", "fold_year", "date"]
OPEN_LOOP = "e7_open_loop"
PERSISTENCE = "e7_persistence"


def restrict_to_common_days(frame: pd.DataFrame, required_models: list[str]) -> pd.DataFrame:
    """Keep only the forecast days (series, lead, fold year, date) that every required model forecast."""
    counts = frame[frame["model"].isin(required_models)].groupby(KEYS)["model"].nunique()
    common = counts[counts == len(required_models)].index
    index = frame.set_index(KEYS).index
    return frame[index.isin(common)].reset_index(drop=True)


def in_monsoon(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[frame["date"].dt.month.isin(folds.MONSOON_MONTHS)]


def gain_table(frame: pd.DataFrame, groups: dict[str, str], period: str = "monsoon") -> pd.DataFrame:
    """Per model, series, lead and fold year: sums of squared error and the gains against the open loop and persistence."""
    data = in_monsoon(frame) if period == "monsoon" else frame
    data = data.assign(sq_error=(data["obs"] - data["pred"]) ** 2, sq_error_persistence=(data["obs"] - data["base"]) ** 2)
    keys = ["model", "series", "lead", "fold_year"]
    table = data.groupby(keys).agg(n=("obs", "size"), sse=("sq_error", "sum"),
                                   sse_persistence=("sq_error_persistence", "sum")).reset_index()
    table["rmse_cfs"] = np.sqrt(table["sse"] / table["n"])
    table["pnse"] = 1 - table["sse"] / table["sse_persistence"]
    reference = table[table["model"] == OPEN_LOOP].set_index(["series", "lead", "fold_year"])
    joined = table.join(reference[["sse", "rmse_cfs", "pnse"]].add_suffix("_open_loop"), on=["series", "lead", "fold_year"])
    joined["skill_vs_open_loop"] = 1 - joined["sse"] / joined["sse_open_loop"]
    joined["pnse_gain_vs_open_loop"] = joined["pnse"] - joined["pnse_open_loop"]
    joined["rmse_reduction_vs_open_loop_pct"] = 100 * (1 - joined["rmse_cfs"] / joined["rmse_cfs_open_loop"])
    joined["rmse_reduction_vs_persistence_pct"] = 100 * (1 - np.sqrt(joined["sse"] / joined["sse_persistence"]))
    joined["group"] = joined["series"].map(groups)
    joined["period"] = period
    return joined.drop(columns=["sse_open_loop", "sse_persistence", "rmse_cfs_open_loop", "pnse_open_loop"])


def fade_by_group(gains: pd.DataFrame) -> pd.DataFrame:
    """Median over the series of each group: gain against the open loop by lead, and its size relative to lead 1."""
    table = (gains.groupby(["model", "group", "fold_year", "lead"])
             .agg(skill_vs_open_loop=("skill_vs_open_loop", "median"), pnse=("pnse", "median"),
                  rmse_reduction_vs_open_loop_pct=("rmse_reduction_vs_open_loop_pct", "median")).reset_index())
    first = table[table["lead"] == 1].set_index(["model", "group", "fold_year"])["skill_vs_open_loop"]
    table["share_of_lead1_gain"] = table["skill_vs_open_loop"] / table.set_index(["model", "group", "fold_year"]).index.map(first)
    return table


def fade_along_cascade(gains: pd.DataFrame, cascade: list[str]) -> pd.DataFrame:
    """The gain against the open loop at each series of the cascade (headwater, Jinnah, Chashma), by lead."""
    part = gains[gains["series"].isin(cascade)]
    table = part.pivot_table(index=["model", "fold_year", "series"], columns="lead", values="skill_vs_open_loop")
    table.columns = [f"skill_vs_open_loop_lead{lead}" for lead in table.columns]
    table = table.reset_index()
    table["series"] = pd.Categorical(table["series"], cascade, ordered=True)
    return table.sort_values(["model", "fold_year", "series"]).reset_index(drop=True)


def open_loop_monitor(frame: pd.DataFrame, climatology: pd.DataFrame | None = None) -> pd.DataFrame:
    """The open-loop twin's own skill, per series, lead, year and period: numbers Darya can watch without assimilation.

    Columns: NSE and KGE of the twin against observations, RMSE as a share of the mean observed flow, and (when the
    E1 climatology forecasts are given) 1 - SSE(twin) / SSE(climatology).
    """
    rows = []
    twin = frame[frame["model"] == OPEN_LOOP]
    for period in ("monsoon", "all"):
        data = in_monsoon(twin) if period == "monsoon" else twin
        for (series, lead, year), block in data.groupby(["series", "lead", "fold_year"]):
            obs, pred = block["obs"].to_numpy(), block["pred"].to_numpy()
            row = {"series": series, "lead": lead, "fold_year": year, "period": period, "n": len(obs),
                   "nse": metrics.nse(obs, pred), "kge": metrics.kge(obs, pred)["kge"],
                   "rmse_cfs": float(np.sqrt(np.mean((obs - pred) ** 2))),
                   "rmse_percent_of_mean_flow": float(100 * np.sqrt(np.mean((obs - pred) ** 2)) / obs.mean())}
            if climatology is not None:
                clim = climatology[(climatology["series"] == series) & (climatology["lead"] == lead)
                                   & (climatology["fold_year"] == year)].set_index("date")["pred"]
                dated = block.set_index("date")
                shared = dated.index.intersection(clim.index)
                if len(shared) >= 10:
                    sse_twin = np.sum((dated.loc[shared, "obs"] - dated.loc[shared, "pred"]) ** 2)
                    sse_clim = np.sum((dated.loc[shared, "obs"] - clim.loc[shared]) ** 2)
                    row["skill_vs_climatology"] = float(1 - sse_twin / sse_clim)
            rows.append(row)
    return pd.DataFrame(rows)


def rolling_monitor(frame: pd.DataFrame, series: str, lead: int, rung: str, window_days: int = 30) -> pd.DataFrame:
    """Rolling open-loop error (% of the mean flow) and rolling assimilation gain of `rung`, by forecast day."""
    part = frame[(frame["series"] == series) & (frame["lead"] == lead)]
    twin = part[part["model"] == OPEN_LOOP].set_index("date").sort_index()
    other = part[part["model"] == rung].set_index("date").sort_index().reindex(twin.index)
    error_twin = (twin["obs"] - twin["pred"]) ** 2
    error_rung = (other["obs"] - other["pred"]) ** 2
    window = f"{window_days}D"
    rmse_twin = np.sqrt(error_twin.rolling(window).mean())
    return pd.DataFrame({
        "open_loop_rmse_percent_of_mean_flow": 100 * rmse_twin / twin["obs"].rolling(window).mean(),
        "rolling_skill_vs_open_loop": 1 - error_rung.rolling(window).sum() / error_twin.rolling(window).sum()})


def graph_effect(frame: pd.DataFrame, series: list[str], resamples: int, block_days: int) -> pd.DataFrame:
    """Change in persistence-NSE from adding graph propagation to the gain-decay state update, with a block-bootstrap interval."""
    rows = []
    data = in_monsoon(frame)
    for (name, lead, year), with_graph in data[(data["model"] == "e7_state_plus_graph")
                                               & data["series"].isin(series)].groupby(["series", "lead", "fold_year"]):
        without = data[(data["model"] == "e7_state_gain_decay") & (data["series"] == name) & (data["lead"] == lead)
                       & (data["fold_year"] == year)]
        if len(with_graph) < 2 * block_days:
            continue
        estimate, low, high = metrics.block_bootstrap_delta(
            with_graph.set_index("date").sort_index(), without.set_index("date").sort_index(), metrics.pnse_of_table,
            block_days=block_days, resamples=resamples)
        rows.append({"series": name, "lead": lead, "fold_year": year, "delta_pnse": estimate, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)
