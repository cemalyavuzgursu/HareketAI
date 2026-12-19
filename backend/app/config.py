from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Infrastructure settings only. API keys are never configured here (admin panel only)."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    database_url: str
    test_database_url: str | None = None
    data_dir: Path = Path("/data")
    app_env: Literal["prod", "dev", "test"] = "prod"
    cookie_secure: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
