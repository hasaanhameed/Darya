"""Features, leave-one-season-out forecasts and scores for the FFC benchmark.

Issue on the morning of day t; the newest value is day t-1 (FFC known one day later).
Row label = the target day. For lead k the newest input is k days before the target day.
"""

import numpy as np
import pandas as pd
from sklearn.kernel_ridge import KernelRidge
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from benchmark_data import SEASONS, log_flow

RIDGE_ALPHAS = np.logspace(-2, 4, 13)


def lagged(panel: pd.DataFrame, column: str, lags: range, lead: int) -> pd.DataFrame:
    """Log of `column` at (target day - lead - j + 1) for each j in lags, shifted inside each season only."""
    out = {}
    values = log_flow(panel[column])
    for j in lags:
        shift = lead + j - 1
        out[f"{column}_lag{j}"] = values.groupby(panel.season).shift(shift)
    return pd.DataFrame(out, index=panel.index)


def season_columns(panel: pd.DataFrame) -> pd.DataFrame:
    day = panel.index.dayofyear
    return pd.DataFrame({"season_sin": np.sin(2 * np.pi * day / 365.25),
                         "season_cos": np.cos(2 * np.pi * day / 365.25)}, index=panel.index)


def build_design(panel, target_col, lead, own_cols, upstream_cols, own_lags=7, upstream_lags=7, extra=None):
    """Returns (X, y_log, persistence_cfs, target_cfs, season) with rows that have every value."""
    parts = [lagged(panel, c, range(1, own_lags + 1), lead) for c in own_cols]
    parts += [lagged(panel, c, range(1, upstream_lags + 1), lead) for c in upstream_cols]
    parts.append(season_columns(panel))
    if extra is not None:
        parts.append(extra)
    X = pd.concat(parts, axis=1)
    target = panel[target_col]
    persistence = panel[target_col].groupby(panel.season).shift(lead)
    frame = pd.concat([X, target.rename("target"), persistence.rename("persistence"), panel.season], axis=1).dropna()
    return (frame[X.columns], log_flow(frame["target"]), frame["persistence"], frame["target"], frame["season"])


def ridge():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=RIDGE_ALPHAS))


def kernel_ridge():
    grid = {"kernelridge__alpha": [1.0, 10.0], "kernelridge__gamma": [0.01, 0.05]}
    return GridSearchCV(make_pipeline(StandardScaler(), KernelRidge(kernel="rbf")), grid,
                        cv=GroupKFold(n_splits=3), scoring="neg_mean_squared_error")


def loso_predict(X, y_log, season, make_model, seasons=SEASONS):
    """Leave-one-season-out predictions in cfs (same index as X)."""
    pred = pd.Series(np.nan, index=X.index)
    for test in seasons:
        test_rows, train_rows = season == test, season != test
        if test_rows.sum() == 0 or train_rows.sum() < 50:
            continue
        model = make_model()
        if isinstance(model, GridSearchCV):
            model.fit(X[train_rows], y_log[train_rows], groups=season[train_rows])
        else:
            model.fit(X[train_rows], y_log[train_rows])
        pred[test_rows] = np.expm1(model.predict(X[test_rows]))
    return pred


def climatology_predict(panel, target_col, index, season):
    """Mean flow on the same calendar day in the other seasons."""
    by_day = panel[target_col].groupby([panel.season, panel.index.strftime("%m-%d")]).first().unstack(0)
    pred = []
    for day, s in zip(index, season):
        others = by_day.loc[day.strftime("%m-%d")].drop(index=s, errors="ignore")
        pred.append(others.mean())
    return pd.Series(pred, index=index)


def pnse(pred, truth, persistence):
    ok = pred.notna()
    return 1 - ((pred[ok] - truth[ok]) ** 2).sum() / ((persistence[ok] - truth[ok]) ** 2).sum()


def block_bootstrap_difference(pred_a, pred_b, truth, persistence, block=10, resamples=1000, seed=0):
    """95% interval of pNSE(a) - pNSE(b) from 10-day blocks of test days."""
    ok = pred_a.notna() & pred_b.notna()
    a, b, t, p = (s[ok].to_numpy() for s in (pred_a, pred_b, truth, persistence))
    n = len(t)
    if n < 2 * block:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    diffs = []
    for _ in range(resamples):
        idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, n // block)])
        base = ((p[idx] - t[idx]) ** 2).sum()
        diffs.append((((b[idx] - t[idx]) ** 2).sum() - ((a[idx] - t[idx]) ** 2).sum()) / base)
    point = (((b - t) ** 2).sum() - ((a - t) ** 2).sum()) / ((p - t) ** 2).sum()
    return point, np.percentile(diffs, 2.5), np.percentile(diffs, 97.5)
