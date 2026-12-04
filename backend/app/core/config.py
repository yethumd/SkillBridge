"""Application settings, read from environment variables / the repo-root .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repo root is three levels above `app`
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM (company-provided Ollama endpoint)
    llm_base_url: str
    llm_model: str = "gemma4:26b"
    llm_timeout_seconds: float = 90.0
    llm_max_retries: int = 3
    llm_max_concurrency: int = 3
    llm_chaos_mode: Literal["off", "bad_json", "timeout", "down"] = "off"

    # API
    cors_origins: list[str] = ["http://localhost:5173"]
    max_upload_mb: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()
