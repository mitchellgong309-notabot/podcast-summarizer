"""应用配置管理 — pydantic-settings + .env"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM ──────────────────────────────────────────
    llm_provider: str = "openrouter"  # "openrouter" | "minimax"

    # OpenRouter
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemini-2.0-flash-001"

    # Minimax
    minimax_api_key: str = ""
    minimax_model: str = "MiniMax-Text-01"

    # ── Whisper ──────────────────────────────────────
    whisper_model: str = "large-v3"
    whisper_device: str = "auto"  # "auto" | "cpu" | "cuda"

    # ── Server ───────────────────────────────────────
    server_name: str = "0.0.0.0"
    server_port: int = 7860


@lru_cache
def get_settings() -> Settings:
    return Settings()
