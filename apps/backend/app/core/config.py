import datetime as dt
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# apps/backend/.env, located relative to this file so it is found from any working directory
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE)

    database_url: str

    # Data-source accounts. Only the ingestion scripts that need them check they are set.
    ewds_api_key: str | None = None  # Copernicus EWDS (GloFAS)
    earthdata_username: str | None = None  # NASA Earthdata (IMERG)
    earthdata_password: str | None = None
    gee_project: str | None = None  # Google Earth Engine (Sentinel-1); login via `earthengine authenticate`

    # The days the dashboard replays (ADR-054). The default is the 2022 flood season, where every source overlaps.
    # It starts on 7 July: the readings start on 1 July, and a forecast needs 7 days of them.
    replay_first_day: dt.date = dt.date(2022, 7, 7)
    replay_last_day: dt.date = dt.date(2022, 10, 31)

    # Written by scripts.build_gauge_off. Without these files the dashboard has no gauge-off simulation (ADR-056).
    gauge_off_dir: Path = REPO_ROOT / "data" / "derived" / "gauge_off"

    # Browser origins allowed to call the API (the Next.js dashboard).
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
