"""Application settings, read from environment variables and the root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # extra="ignore": .env also holds POSTGRES_* values, which only Docker reads.
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str
    app_env: str = "dev"
    onnx_model_path: Path = Path("disease_classifier_v1/model.onnx")


@lru_cache
def get_settings() -> Settings:
    return Settings()
