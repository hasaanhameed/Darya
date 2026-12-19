"""Run the E7 ladder over the cross-validation folds: open loop, state update, graph residual propagation.

For a held-out year Y and one series and lead:
  1. The open-loop ridge is fitted on the training days (every year except Y, with the 30-day purge).
  2. Its errors on the training days must look like errors on unseen days, so they are *out of fold*:
     the open loop for training year y comes from a model fitted without y (and without Y).
  3. State-update gains, decays and graph gains are fitted on those out-of-fold errors.
  4. Choices (ridge penalty, residual days, decay, noise ratio) are scored on the supplementary years only
     (folds.inner_validation_years), with Y left out of their fits too.
Forecast rows follow the harness columns: date, series, lead, fold_year, model, seed, obs, base, pred.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.forecast import folds
from app.forecast.graph_propagation import GraphResidualPropagation
from app.forecast.open_loop import OpenLoopRidge, build_open_loop_table, by_target_day
from app.forecast.panel import AsOfView
from app.forecast.state_updating import (GainDecayUpdate, KalmanUpdate, corrected_cfs, residual_history,
                                         target_residual)
from app.forecast.targets import TARGETS, Target, measured_ancestors

GHAZI_BAROTHA = Target("ghazi_barotha_outflow", "ghazi_barotha", "outflow_cfs", "main_stem")
LADDER_SERIES = [*TARGETS, GHAZI_BAROTHA]       # Ghazi Barotha is not scored, but its error feeds Jinnah and Chashma
SELECTION_LEADS = (1, 2, 3)
MIN_TRAIN_ROWS = 60
MIN_CHECK_ROWS = 10
RUNG_OPEN_LOOP = "e7_open_loop"
RUNG_PERSISTENCE = "e7_persistence"
RUNG_GAIN_DECAY = "e7_state_gain_decay"
RUNG_KALMAN = "e7_state_kalman"
RUNG_GRAPH_ONLY = "e7_graph_only"
RUNG_STATE_PLUS_GRAPH = "e7_state_plus_graph"


@dataclass
class Prepared:
    """Everything the updates need for one series, lead and set of held-out years."""
    table: pd.DataFrame
    lead: int
    train_index: pd.DatetimeIndex     # training issue days that have an observed target
    open_loop_log: pd.Series          # open-loop log1p prediction per issue day; out of fold on training days
    history: pd.DataFrame             # residuals of days T-1..T-7 per issue day
    residual: pd.Series               # residual of the target day per issue day (what updates must predict)


def usable_rows(table: pd.DataFrame, lead: int, days) -> pd.DataFrame:
    rows = table.loc[table.index.intersection(days)]
    return rows[rows[f"obs_h{lead}_cfs"].notna()]


def choose_open_loop_alpha(table: pd.DataFrame, lead: int, test_year: int, grid: list[float]) -> float:
    """The ridge penalty with the lowest mean (1 - NSE) of the open loop on the supplementary validation years."""
    mean_loss = {}
    for alpha in grid:
        losses = []
        for year in folds.inner_validation_years(test_year):
            fit_rows = usable_rows(table, lead, folds.train_dates(table.index, [test_year, year]))
            check_rows = usable_rows(table, lead, table.index[table.index.year == year])
            if len(fit_rows) < MIN_TRAIN_ROWS or len(check_rows) < MIN_CHECK_ROWS:
                continue
            observed = check_rows[f"obs_h{lead}_cfs"].to_numpy()
            predicted = OpenLoopRidge(alpha).fit(fit_rows, lead).predict_cfs(check_rows, lead)
            losses.append(np.sum((observed - predicted) ** 2) / np.sum((observed - observed.mean()) ** 2))
        mean_loss[alpha] = np.mean(losses) if losses else np.inf
    return min(mean_loss, key=mean_loss.get)


def prepare_fold(views: dict[str, AsOfView], target: Target, table: pd.DataFrame, lead: int,
                 held_out: list[int], alpha: float) -> Prepared | None:
    train_days = folds.train_dates(table.index, held_out)
    fit_rows = usable_rows(table, lead, train_days)
    if len(fit_rows) < MIN_TRAIN_ROWS:
        return None
    open_loop_log = OpenLoopRidge(alpha).fit(fit_rows, lead).predict_log(table)
    for year in sorted(set(fit_rows.index.year)):          # out-of-fold open loop on the training days
        inner_rows = usable_rows(table, lead, folds.train_dates(table.index, [*held_out, year]))
        days_of_year = table.index[(table.index.year == year) & table.index.isin(train_days)]
        if len(inner_rows) >= MIN_TRAIN_ROWS and len(days_of_year) > 0:
            open_loop_log.loc[days_of_year] = OpenLoopRidge(alpha).fit(inner_rows, lead).predict_log(table.loc[days_of_year])
    history = residual_history(views, target, by_target_day(open_loop_log, lead))
    residual = target_residual(table, open_loop_log, lead)
    return Prepared(table, lead, fit_rows.index.intersection(residual.dropna().index), open_loop_log, history, residual)


def make_state_update(kind: str, params):
    if kind == "gain_decay":
        return GainDecayUpdate(*params)
    return KalmanUpdate(params)


def corrections(prepared: dict[str, Prepared], series_key: str, lead: int, state_choice: tuple[str, object],
                penalty: float | None, upstream_keys: dict[str, str]) -> tuple[dict[str, pd.Series], dict]:
    """Corrections (log1p units, per issue day) of the state update and, when there is an upstream, the graph rungs.

    `upstream_keys` maps an upstream node to its series key in `prepared`. Also returns the fitted numbers.
    """
    own = prepared[series_key]
    train = own.train_index
    update = make_state_update(*state_choice)
    update.fit(own.history.loc[train], own.residual.loc[train])
    state = update.correction(own.history, lead)
    fitted = {"state_gain": getattr(update, "gain", np.nan), "state_persistence": getattr(update, "persistence", np.nan)}
    result = {"state": state}
    if upstream_keys:
        histories = {node: prepared[key].history for node, key in upstream_keys.items()}
        for name, goal in (("graph_only", own.residual), ("state_plus_graph", own.residual - state)):
            graph = GraphResidualPropagation(list(upstream_keys), penalty)
            graph.fit({n: h.loc[train] for n, h in histories.items()}, lead, goal.loc[train])
            result[name] = graph.correction(histories, lead) + (state if name == "state_plus_graph" else 0.0)
            fitted[f"{name}_lags"] = str(graph.travel_lags)
            fitted[f"{name}_gains"] = str({n: round(float(g), 3) for n, g in graph.gains.items()})
    return result, fitted


def persistence_ratio(prepared: Prepared, correction: pd.Series, year: int) -> float:
    """SSE of the corrected forecast over SSE of persistence, on the days of `year`; the selection score."""
    rows = prepared.table[(prepared.table.index.year == year) & prepared.table["base_cfs"].notna()
                          & prepared.table[f"obs_h{prepared.lead}_cfs"].notna()]
    if len(rows) < MIN_CHECK_ROWS:
        return np.nan
    observed, base = rows[f"obs_h{prepared.lead}_cfs"].to_numpy(), rows["base_cfs"].to_numpy()
    predicted = corrected_cfs(prepared.open_loop_log.loc[rows.index], correction.loc[rows.index])
    return float(np.sum((observed - predicted) ** 2) / np.sum((observed - base) ** 2))


class LadderRunner:
    def __init__(self, views: dict[str, AsOfView], tables: dict[str, pd.DataFrame], settings: dict):
        self.views, self.tables, self.settings = views, tables, settings
        self.alphas: dict = {}
        self.prepared: dict = {}

    def alpha(self, series_key: str, lead: int, test_year: int) -> float:
        key = (series_key, lead, test_year)
        if key not in self.alphas:
            self.alphas[key] = choose_open_loop_alpha(self.tables[series_key], lead, test_year,
                                                      self.settings["open_loop"]["alpha_grid"])
        return self.alphas[key]

    def fold(self, series_key: str, lead: int, test_year: int, held_out: tuple) -> Prepared | None:
        key = (series_key, lead, test_year, held_out)
        if key not in self.prepared:
            target = next(t for t in LADDER_SERIES if t.key == series_key)
            self.prepared[key] = prepare_fold(self.views, target, self.tables[series_key], lead, list(held_out),
                                              self.alpha(series_key, lead, test_year))
        return self.prepared[key]

    def fold_set(self, series_keys: list[str], lead: int, test_year: int, held_out: tuple) -> dict[str, Prepared] | None:
        prepared = {key: self.fold(key, lead, test_year, held_out) for key in series_keys}
        return None if any(value is None for value in prepared.values()) else prepared

    def choose(self, series_key: str, test_year: int, upstream_keys: dict[str, str]):
        """Best state update per kind, and best graph penalty per graph rung, by mean SSE ratio to persistence on inner years.
        The graph rungs are built on the state update kind named in the settings."""
        config = self.settings["state_update"]
        candidates = [("gain_decay", (days, decay)) for days in config["residual_days_grid"]
                      for decay in config["decay_grid"]] + [("kalman", ratio) for ratio in config["noise_ratio_grid"]]
        losses = {candidate_key(c): [] for c in candidates}
        needed = [series_key, *upstream_keys.values()]
        inner = [(lead, year) for lead in SELECTION_LEADS for year in folds.inner_validation_years(test_year)]
        sets = {(lead, year): self.fold_set(needed, lead, test_year, (test_year, year)) for lead, year in inner}
        for (lead, year), prepared in sets.items():
            if prepared is None:
                continue
            for candidate in candidates:
                result, _ = corrections(prepared, series_key, lead, candidate, None, {})
                losses[candidate_key(candidate)].append(persistence_ratio(prepared[series_key], result["state"], year))
        best = {}
        for kind in ("gain_decay", "kalman"):
            options = {candidate_key(c): c for c in candidates if c[0] == kind}
            best[kind] = options[min(options, key=lambda k: np.nanmean(losses[k]) if not np.all(np.isnan(losses[k])) else np.inf)]
        best_penalty = None
        if upstream_keys:
            state_kind = self.settings["graph"]["state_update_kind"]
            graph_losses = {}
            for penalty in self.settings["graph"]["ridge_penalty_grid"]:
                scores = []
                for (lead, year), prepared in sets.items():
                    if prepared is not None:
                        result, _ = corrections(prepared, series_key, lead, best[state_kind], penalty, upstream_keys)
                        scores.append(persistence_ratio(prepared[series_key], result["state_plus_graph"], year))
                graph_losses[penalty] = np.nanmean(scores) if scores else np.inf
            best_penalty = min(graph_losses, key=graph_losses.get)
        return best, best_penalty

    def run_series(self, target: Target, test_year: int, leads) -> tuple[list[pd.DataFrame], list[dict]]:
        series_key = target.key
        upstream_keys = {node: f"{node}_outflow" for node in measured_ancestors(target.node_id)} \
            if target.variable == "outflow_cfs" else {}
        best, penalty = self.choose(series_key, test_year, upstream_keys)
        frames, parameter_rows = [], []
        for lead in leads:
            prepared = self.fold_set([series_key, *upstream_keys.values()], lead, test_year, (test_year,))
            if prepared is None:
                continue
            own = prepared[series_key]
            table = own.table
            test_rows = table[(table.index.year == test_year) & table["base_cfs"].notna()
                              & table[f"obs_h{lead}_cfs"].notna()]
            if len(test_rows) < MIN_CHECK_ROWS:
                continue
            rungs = {RUNG_OPEN_LOOP: None, RUNG_PERSISTENCE: None}
            fitted_numbers = {}
            for rung, kind in ((RUNG_GAIN_DECAY, "gain_decay"), (RUNG_KALMAN, "kalman")):
                result, fitted_numbers[kind] = corrections(prepared, series_key, lead, best[kind], None, {})
                rungs[rung] = result["state"]
            if upstream_keys:
                result, graph_numbers = corrections(prepared, series_key, lead, best[self.settings["graph"]["state_update_kind"]], penalty,
                                                    upstream_keys)
                rungs[RUNG_GRAPH_ONLY], rungs[RUNG_STATE_PLUS_GRAPH] = result["graph_only"], result["state_plus_graph"]
            open_loop = own.open_loop_log.loc[test_rows.index]
            for rung, correction in rungs.items():
                if rung == RUNG_PERSISTENCE:
                    pred = test_rows["base_cfs"].to_numpy()
                elif correction is None:
                    pred = corrected_cfs(open_loop, pd.Series(0.0, index=open_loop.index))
                else:
                    pred = corrected_cfs(open_loop, correction.loc[test_rows.index])
                frames.append(pd.DataFrame({
                    "date": test_rows.index + pd.Timedelta(days=lead - 1), "series": series_key, "lead": lead,
                    "fold_year": test_year, "model": rung, "seed": 0, "obs": test_rows[f"obs_h{lead}_cfs"].to_numpy(),
                    "base": test_rows["base_cfs"].to_numpy(), "pred": pred}))
            parameter_rows.append({
                "series": series_key, "lead": lead, "fold_year": test_year, "open_loop_alpha": self.alpha(series_key, lead, test_year),
                "gain_decay_choice": str(best["gain_decay"][1]), "gain_decay_gain": fitted_numbers["gain_decay"]["state_gain"],
                "kalman_noise_ratio": best["kalman"][1], "kalman_persistence": fitted_numbers["kalman"]["state_persistence"],
                "graph_penalty": penalty,
                **({"graph_only_lags": graph_numbers["graph_only_lags"], "graph_only_gains": graph_numbers["graph_only_gains"],
                    "state_plus_graph_lags": graph_numbers["state_plus_graph_lags"],
                    "state_plus_graph_gains": graph_numbers["state_plus_graph_gains"]} if upstream_keys else {})})
        return frames, parameter_rows


def candidate_key(candidate: tuple) -> str:
    return f"{candidate[0]}:{candidate[1]}"


def build_ladder_tables(views: dict[str, AsOfView], leads) -> dict[str, pd.DataFrame]:
    return {target.key: build_open_loop_table(views, target, leads) for target in LADDER_SERIES}


def run_year(dataset_file: str, settings: dict, test_year: int, leads) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One held-out year, loaded from the frozen dataset (so that worker processes can run years in parallel)."""
    from pathlib import Path

    from app.forecast.panel import build_views, load_panel

    views = build_views(load_panel(Path(dataset_file)))
    return run_ladder(views, settings, [test_year], leads)


def run_ladder(views: dict[str, AsOfView], settings: dict, test_years: list[int], leads) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Forecast frame (rungs open loop, persistence, state updates, graph propagation) and the fitted numbers."""
    runner = LadderRunner(views, build_ladder_tables(views, leads), settings)
    frames, parameters = [], []
    for test_year in test_years:
        for target in TARGETS:
            new_frames, new_parameters = runner.run_series(target, test_year, leads)
            frames += new_frames
            parameters += new_parameters
        print(f"  ladder fold {test_year} done", flush=True)
    return pd.concat(frames, ignore_index=True), pd.DataFrame(parameters)
