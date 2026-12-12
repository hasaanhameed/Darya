import numpy as np
import pandas as pd

from app.forecast.learning_curve import learning_curve_frame, nearest_years


def test_nearest_years_orders_by_distance_and_breaks_ties_to_the_earlier_year():
    assert nearest_years(2025, [2022, 2023, 2024, 2025, 2026], 3) == [2024, 2026, 2023]
    assert nearest_years(2022, [2022, 2023, 2024, 2025, 2026], 2) == [2023, 2024]


def synthetic_table() -> pd.DataFrame:
    index = pd.date_range("2022-01-01", "2026-12-31")
    generator = np.random.default_rng(0)
    flow = 1000 + np.cumsum(generator.normal(0, 20, len(index)))
    table = pd.DataFrame({"own_lag1": np.log1p(flow), "base_cfs": flow, "prev_cfs": flow}, index=index)
    for lead in (1, 2, 3):
        table[f"obs_h{lead}_cfs"] = flow * 1.01
    return table


def test_training_years_are_only_the_chosen_years_and_stay_out_of_the_test_year():
    frame = learning_curve_frame({"s": synthetic_table()}, [2025], [1, 2], [10.0, 1000.0], leads=(1,))
    assert set(frame["model"]) == {"ridge_last1", "ridge_last2"}
    assert frame[frame["model"] == "ridge_last1"]["train_years"].iloc[0] == "2024"
    assert frame[frame["model"] == "ridge_last2"]["train_years"].iloc[0] == "2024,2026"
    assert (frame["date"].dt.year == 2025).all()


def test_more_years_means_more_training_rows():
    frame = learning_curve_frame({"s": synthetic_table()}, [2025], [1, 3], [10.0], leads=(1,))
    rows = frame.groupby("model")["train_rows"].first()
    assert rows["ridge_last3"] > rows["ridge_last1"]
