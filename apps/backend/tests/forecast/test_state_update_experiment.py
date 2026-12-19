import pandas as pd

from app.forecast.state_update_experiment import (LADDER_SERIES, LadderRunner, build_ladder_tables)
from app.forecast.targets import TARGET_BY_KEY

SETTINGS = {
    "open_loop": {"alpha_grid": [100.0, 1000.0]},
    "state_update": {"residual_days_grid": [1, 3], "decay_grid": [0.8], "noise_ratio_grid": [0.3]},
    "graph": {"state_update_kind": "gain_decay", "ridge_penalty_grid": [0.01]},
}
LEADS = (1, 2)
CHANGE_FROM = pd.Timestamp("2025-07-01")
MODELS = ["e7_open_loop", "e7_state_gain_decay", "e7_state_kalman", "e7_graph_only", "e7_state_plus_graph"]


def forecasts(views) -> pd.DataFrame:
    runner = LadderRunner(views, build_ladder_tables(views, (1, 2, 3)), SETTINGS)
    frames, _ = runner.run_series(TARGET_BY_KEY["jinnah_outflow"], 2025, LEADS)
    frame = pd.concat(frames, ignore_index=True)
    frame["issue_day"] = frame["date"] - pd.to_timedelta(frame["lead"] - 1, unit="D")
    return frame.set_index(["model", "lead", "issue_day"]).sort_index()


def test_no_rung_uses_an_observation_from_the_issue_day_or_later(make_views, days):
    before = forecasts(make_views(5))
    after = forecasts(make_views(5, rewrite_from=CHANGE_FROM))     # every flow and level from 1 July 2025 rewritten
    for model in MODELS:
        for lead in LEADS:
            old = before.loc[(model, lead), "pred"].loc[:CHANGE_FROM]
            new = after.loc[(model, lead), "pred"].loc[:CHANGE_FROM]
            assert len(old) > 100
            assert old.equals(new), f"{model} lead {lead} changed when only days from the issue day on were rewritten"


def test_a_state_update_does_react_to_yesterdays_observation(make_views, days):
    before = forecasts(make_views(5))
    after = forecasts(make_views(5, rewrite_from=CHANGE_FROM - pd.Timedelta(days=1)))
    day = CHANGE_FROM
    assert before.loc[("e7_state_gain_decay", 1, day), "pred"] != after.loc[("e7_state_gain_decay", 1, day), "pred"]
    assert before.loc[("e7_open_loop", 1, day), "pred"] == after.loc[("e7_open_loop", 1, day), "pred"]


def test_ghazi_barotha_is_in_the_ladder_but_not_scored(make_views, days):
    assert "ghazi_barotha_outflow" in [series.key for series in LADDER_SERIES]
    assert "ghazi_barotha_outflow" not in set(forecasts(make_views(5)).index.get_level_values(0))
