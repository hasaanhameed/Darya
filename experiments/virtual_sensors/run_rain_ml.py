"""Classical machine-learning rain virtual gauges.

Every model sees the same flat features (rain_features.py). Most predict sqrt(mm), which tames the
heavy right tail; predictions are squared back to mm. Tweedie and the hurdle model work in mm.

Run: python run_rain_ml.py [model ...] [--variant main|block|thin75|...]   (no model = all models)
"""

import argparse
import time

import lightgbm as lgb
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

from rain_data import N_FOLDS, load_rain_data, prediction_file, save_predictions
from rain_features import CONTEXT_FIELDS, fold_samples

SEED = 0
WET_MM = 0.1


def fill_missing(train_x, test_x):
    medians = np.nanmedian(train_x, axis=0)
    medians = np.where(np.isnan(medians), 0.0, medians)
    return np.where(np.isnan(train_x), medians, train_x), np.where(np.isnan(test_x), medians, test_x)


def subsample(n, size, seed=SEED):
    return np.random.default_rng(seed).choice(n, size=min(size, n), replace=False)


def fit_sqrt_model(model, train_x, train_y, test_x, train_stations):
    """Fit on sqrt(mm). Squaring a mean of sqrt values is biased low, so add back the residual variance
    (E[y] = mu^2 + var), measured on 15% of training stations held out from the fit."""
    rng = np.random.default_rng(SEED)
    stations = np.unique(train_stations)
    held = np.isin(train_stations, rng.choice(stations, max(1, int(0.15 * len(stations))), replace=False))
    model.fit(train_x[~held], np.sqrt(train_y[~held]))
    residual_var = np.mean((model.predict(train_x[held]) - np.sqrt(train_y[held])) ** 2)
    return np.clip(model.predict(test_x), 0, None) ** 2 + residual_var


def lgb_params(**extra):
    return dict(n_estimators=600, learning_rate=0.05, num_leaves=63, min_child_samples=50,
                subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=SEED, verbose=-1, **extra)


def ridge(train, test):
    tr, te = fill_missing(train.flat, test.flat)
    return fit_sqrt_model(make_pipeline(StandardScaler(), Ridge(alpha=1.0)), tr, train.y_mm, te, train.stations)


def knn(train, test):
    cols = [CONTEXT_FIELDS.index(c) for c in ["idw_p1", "idw_p2", "idw_p3", "kriging", "mean_k", "max_k",
                                              "frac_wet_k", "regional_mean_300km", "interp_clim_mm"]]
    tr, te = fill_missing(train.context[:, cols], test.context[:, cols])
    return fit_sqrt_model(make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=50, n_jobs=-1)),
                          tr, train.y_mm, te, train.stations)


def svr(train, test):
    cols = [CONTEXT_FIELDS.index(c) for c in ["idw_p2", "kriging", "max_k", "frac_wet_k", "interp_clim_mm"]]
    tr, te = fill_missing(train.context[:, cols], test.context[:, cols])
    rows = subsample(len(tr), 20000)
    return fit_sqrt_model(make_pipeline(StandardScaler(), SVR(C=3.0, epsilon=0.1)), tr[rows], train.y_mm[rows], te, train.stations[rows])


def random_forest(train, test):
    tr, te = fill_missing(train.flat, test.flat)
    model = RandomForestRegressor(n_estimators=100, min_samples_leaf=10, max_features=0.33, max_samples=0.5,
                                  n_jobs=-1, random_state=SEED)
    return fit_sqrt_model(model, tr, train.y_mm, te, train.stations)


def extra_trees(train, test):
    tr, te = fill_missing(train.flat, test.flat)
    model = ExtraTreesRegressor(n_estimators=100, min_samples_leaf=10, max_features=0.5, max_samples=0.5,
                                bootstrap=True, n_jobs=-1, random_state=SEED)
    return fit_sqrt_model(model, tr, train.y_mm, te, train.stations)


def hist_gbm(train, test):
    model = HistGradientBoostingRegressor(max_iter=600, learning_rate=0.05, max_leaf_nodes=63, random_state=SEED)
    return fit_sqrt_model(model, train.flat, train.y_mm, test.flat, train.stations)


def lightgbm_sqrt(train, test):
    return fit_sqrt_model(lgb.LGBMRegressor(**lgb_params()), train.flat, train.y_mm, test.flat, train.stations)


def lightgbm_mm(train, test):
    """Plain L2 on mm: the loss that matches RMSE directly."""
    model = lgb.LGBMRegressor(**lgb_params())
    model.fit(train.flat, train.y_mm)
    return model.predict(test.flat)


def lightgbm_tweedie(train, test):
    model = lgb.LGBMRegressor(**lgb_params(objective="tweedie", tweedie_variance_power=1.3))
    model.fit(train.flat, train.y_mm)
    return model.predict(test.flat)


def lightgbm_hurdle(train, test):
    """P(wet) x E[amount | wet]: two models, one for occurrence and one for amount."""
    wet = train.y_mm >= WET_MM
    occurrence = lgb.LGBMClassifier(**lgb_params())
    occurrence.fit(train.flat, wet)
    amount = lgb.LGBMRegressor(**lgb_params())
    amount.fit(train.flat[wet], np.log1p(train.y_mm[wet]))
    # log-normal correction so E[amount] is not biased low
    residual_var = np.var(np.log1p(train.y_mm[wet]) - amount.predict(train.flat[wet]))
    expected_amount = np.expm1(amount.predict(test.flat) + residual_var / 2)
    return occurrence.predict_proba(test.flat)[:, 1] * expected_amount


MODELS = {
    "ridge": ridge, "knn": knn, "svr": svr, "random_forest": random_forest, "extra_trees": extra_trees,
    "hist_gbm": hist_gbm, "lightgbm_sqrt": lightgbm_sqrt, "lightgbm_mm": lightgbm_mm,
    "lightgbm_tweedie": lightgbm_tweedie, "lightgbm_hurdle": lightgbm_hurdle,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="*", default=list(MODELS))
    parser.add_argument("--variant", default="main")
    args = parser.parse_args()
    names = args.models
    data = load_rain_data(args.variant)
    for name in names:
        start = time.time()
        for fold in range(N_FOLDS):
            if prediction_file(data, name, fold).exists():  # resume: this fold is already done
                continue
            train, test = fold_samples(data, fold)
            pred = MODELS[name](train, test)
            save_predictions(data, name, fold, test.days, test.stations, pred)
        print(f"{name}: {time.time() - start:.0f}s", flush=True)


if __name__ == "__main__":
    main()
