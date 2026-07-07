"""Application settings, loaded from environment / .env."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://videosearch:videosearch@db:5432/videosearch"

    # Embedding provider
    embedding_provider: str = "fake"
    embed_dim_visual: int = 1024
    embed_dim_text: int = 1024
    twelvelabs_api_key: str = ""
    twelvelabs_base_url: str = "https://api.twelvelabs.io/v1.3"
    twelvelabs_model: str = "Marengo-retrieval-2.7"

    # Transcription
    transcriber: str = "fake"
    openai_api_key: str = ""
    openai_whisper_model: str = "whisper-1"
    openai_base_url: str = "https://api.openai.com/v1"

    # Storage
    storage_provider: str = "local"
    storage_root: str = "/data/media"
    public_base_url: str = "http://localhost:8000"

    # Ingestion
    frame_interval_s: float = 5.0
    http_timeout_s: float = 60.0
    http_max_retries: int = 4

    # Ranking
    w_visual: float = 0.5
    w_transcript: float = 0.5
    merge_window_s: float = 4.0
    search_top_k: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
