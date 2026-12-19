"""Score every saved rain model and write the leaderboard.

Run: python score_rain.py
"""

import pandas as pd

from rain_data import PRED_DIR, RESULTS_DIR, load_predictions
from rain_metrics import per_station_nse, score


def model_names():
    return sorted({p.name.split("__fold")[0] for p in PRED_DIR.glob("*__fold*.pkl")})


def main():
    rows, nse_rows = [], []
    for name in model_names():
        try:
            frame = load_predictions(name)
        except FileNotFoundError as err:
            print(f"skip {err}")
            continue
        overall = score(frame)
        monsoon = score(frame[frame["date"].dt.month.isin([6, 7, 8, 9])])
        flood_2010 = score(frame[(frame["date"] >= "2010-07-20") & (frame["date"] <= "2010-08-31")])
        rows.append({"model": name, **overall,
                     "monsoon_rmse_mm": monsoon["rmse_mm"], "monsoon_r": monsoon["r"],
                     "flood2010_rmse_mm": flood_2010["rmse_mm"], "flood2010_r": flood_2010["r"]})
        nse = per_station_nse(frame)
        nse_rows.append({"model": name, "station_nse_median": nse.median(), "station_nse_p10": nse.quantile(0.1)})
    board = pd.DataFrame(rows).merge(pd.DataFrame(nse_rows), on="model").sort_values("rmse_mm")
    RESULTS_DIR.mkdir(exist_ok=True)
    board.to_csv(RESULTS_DIR / "rain_leaderboard.csv", index=False)
    cols = ["model", "n", "rmse_mm", "mae_mm", "bias_pct", "r", "kge", "wet_csi", "heavy20_csi",
            "heavy50_csi", "monthly_total_r", "flood2010_rmse_mm", "station_nse_median"]
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.3f}".format):
        print(board[cols].to_string(index=False))


if __name__ == "__main__":
    main()
