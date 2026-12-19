import json

import numpy as np

from app.ingest.openmeteo.daily_tables import daily_from_file


def test_daily_values_sum_rain_average_temperature_and_skip_incomplete_days(tmp_path):
    hours = [f"2024-01-01T{h:02d}:00" for h in range(24)] + [f"2024-01-02T{h:02d}:00" for h in range(10)]
    payload = {"hourly": {"time": hours, "temperature_2m": [10.0] * 24 + [20.0] * 10, "precipitation": [1.0] * 24 + [1.0] * 10}}
    path = tmp_path / "era5seamless_skardu_2024.json"
    path.write_text(json.dumps(payload))
    daily = daily_from_file(path, "upper_indus", "skardu").set_index("date")
    assert daily.loc["2024-01-01", "temperature_c"] == 10.0 and daily.loc["2024-01-01", "rain_mm"] == 24.0
    assert np.isnan(daily.loc["2024-01-02", "rain_mm"])
