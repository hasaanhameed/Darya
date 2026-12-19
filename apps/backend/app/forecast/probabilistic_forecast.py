"""A probabilistic forecast table (E6): quantiles in cfs plus the 80% and 95% intervals that are reported.

Rows are forecasts for one target series, lead and target day. `quantiles` holds the predictive distribution
at QUANTILE_LEVELS. `intervals[nominal] = (lower, upper)` are the intervals scored for coverage: the
distribution's own central interval, or a conformal one built around it.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.forecast import conformal, folds
from app.forecast.cmal_model import QUANTILE_LEVELS
from app.forecast.probabilistic_scores import interval_from_quantiles, sort_quantiles
from app.forecast.sequence_data import SequenceData
from app.forecast.targets import TARGETS

NOMINAL_LEVELS = (0.8, 0.95)
META_COLUMNS = ["date", "issue_date", "series", "lead", "fold_year", "obs", "base"]


@dataclass
class ProbForecast:
    model: str
    seed: int                      # -1 for a forecast that combines the seeds
    meta: pd.DataFrame             # META_COLUMNS, one row per forecast
    quantiles: np.ndarray          # [rows, len(QUANTILE_LEVELS)] cfs, sorted
    intervals: dict[float, tuple[np.ndarray, np.ndarray]] = field(default_factory=dict)

    def __post_init__(self):
        self.quantiles = sort_quantiles(np.clip(self.quantiles, 0, None))
        if not self.intervals:
            self.intervals = {nominal: interval_from_quantiles(self.quantiles, QUANTILE_LEVELS, nominal)
                              for nominal in NOMINAL_LEVELS}

    def renamed(self, model: str, intervals: dict | None = None) -> "ProbForecast":
        """The same distribution under another model name, optionally with other (conformal) intervals."""
        return ProbForecast(model, self.seed, self.meta, self.quantiles, intervals if intervals is not None else self.intervals)

    def subset(self, keep: np.ndarray) -> "ProbForecast":
        return ProbForecast(self.model, self.seed, self.meta[keep].reset_index(drop=True), self.quantiles[keep],
                            {n: (low[keep], high[keep]) for n, (low, high) in self.intervals.items()})

    def point_frame(self, how: str = "median") -> pd.DataFrame:
        """The metrics.py columns, with the median (or mean of the quantiles) as `pred`."""
        pred = self.quantiles[:, int(np.argmin(np.abs(QUANTILE_LEVELS - 0.5)))]
        frame = self.meta[["date", "series", "lead", "fold_year", "obs", "base"]].copy()
        frame["model"], frame["seed"], frame["pred"] = self.model, self.seed, pred
        return frame


def from_log_changes(data: SequenceData, rows: np.ndarray, log_change_quantiles: np.ndarray, model: str, seed: int,
                     fold_year: int) -> ProbForecast:
    """Build a forecast from log-change quantiles [rows, S, 3, levels] (the network outputs)."""
    metas, parts = [], []
    for number, target in enumerate(TARGETS):
        for lead in (1, 2, 3):
            obs = data.obs_cfs[rows, number, lead - 1]
            base = data.base_cfs[rows, number]
            keep = np.isfinite(obs) & np.isfinite(base)
            issue = data.dates[rows][keep]
            metas.append(pd.DataFrame({"date": issue + pd.Timedelta(days=lead - 1), "issue_date": issue,
                                       "series": target.key, "lead": lead, "fold_year": fold_year,
                                       "obs": obs[keep], "base": base[keep]}))
            parts.append(np.expm1(np.log1p(base[keep])[:, None] + log_change_quantiles[keep, number, lead - 1]))
    return ProbForecast(model, seed, pd.concat(metas, ignore_index=True), np.concatenate(parts))


def concatenate(forecasts: list[ProbForecast]) -> ProbForecast:
    """Stack forecasts of one model and seed from several folds."""
    return ProbForecast(forecasts[0].model, forecasts[0].seed, pd.concat([f.meta for f in forecasts], ignore_index=True),
                        np.concatenate([f.quantiles for f in forecasts]),
                        {n: (np.concatenate([f.intervals[n][0] for f in forecasts]),
                             np.concatenate([f.intervals[n][1] for f in forecasts])) for n in NOMINAL_LEVELS})


def group_positions(meta: pd.DataFrame):
    """Row positions of every (fold_year, series, lead) group, in issue-day order."""
    for key, rows in meta.groupby(["fold_year", "series", "lead"]):
        yield key, rows.sort_values("issue_date").index.to_numpy()


def with_adaptive_conformal(forecast: ProbForecast, base_name: str) -> dict[str, ProbForecast]:
    """ACI around the forecast's quantiles, per fold year, series and lead; one forecast per step size plus AgACI.

    Works on log1p(flow). Within one test year the forecast learns only from observations already known."""
    meta = forecast.meta
    results: dict[str, dict[float, tuple[np.ndarray, np.ndarray]]] = {}
    for nominal in NOMINAL_LEVELS:
        base_lower, base_upper = (np.log1p(bound) for bound in forecast.intervals[nominal])
        for (_, _, _), positions in group_positions(meta):
            run = conformal.run_adaptive_conformal(
                meta["issue_date"].to_numpy()[positions], meta["date"].to_numpy()[positions],
                np.log1p(meta["obs"].to_numpy()[positions]), base_lower[positions], base_upper[positions], 1 - nominal)
            for name, (lower, upper) in run.items():
                store = results.setdefault(name, {n: (np.zeros(len(meta)), np.zeros(len(meta))) for n in NOMINAL_LEVELS})
                store[nominal][0][positions], store[nominal][1][positions] = np.expm1(lower), np.expm1(upper)
    return {f"{base_name}_{name}": forecast.renamed(f"{base_name}_{name}", {
        n: (np.clip(low, 0, None), np.clip(high, 0, None)) for n, (low, high) in intervals.items()})
        for name, intervals in results.items()}


def with_frozen_split_conformal(forecast: ProbForecast, calibration: dict[int, "ProbForecast"], name: str) -> "ProbForecast":
    """Widen the intervals by one width per fold year, series, lead and nominal level, learned once on a calibration set.

    `calibration[year]` holds forecasts for the calibration monsoon of the fold that holds out `year`. The width is
    never updated afterwards: the setup that Auer et al. (2024) found to lose coverage."""
    intervals = {n: (forecast.intervals[n][0].copy(), forecast.intervals[n][1].copy()) for n in NOMINAL_LEVELS}
    for (year, series, lead), positions in group_positions(forecast.meta):
        reference = calibration[year]
        chosen = ((reference.meta["series"] == series) & (reference.meta["lead"] == lead)).to_numpy()
        for nominal in NOMINAL_LEVELS:
            low, high = reference.intervals[nominal]
            scores = conformal.conformity_scores(np.log1p(reference.meta["obs"].to_numpy()[chosen]),
                                                 np.log1p(low[chosen]), np.log1p(high[chosen]))
            width = conformal.split_conformal_width(scores, 1 - nominal)
            lower, upper = conformal.widen(np.log1p(intervals[nominal][0][positions]),
                                           np.log1p(intervals[nominal][1][positions]), width)
            intervals[nominal][0][positions], intervals[nominal][1][positions] = np.expm1(lower), np.expm1(upper)
    return forecast.renamed(name, {n: (np.clip(low, 0, None), np.clip(high, 0, None)) for n, (low, high) in intervals.items()})


def monsoon_rows(forecast: ProbForecast) -> ProbForecast:
    return forecast.subset(forecast.meta["date"].dt.month.isin(folds.MONSOON_MONTHS).to_numpy())
