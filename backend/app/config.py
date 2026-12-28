from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "Mail Automation System"
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    n8n_webhook_secret: str = "change-me-in-production"
    n8n_outbound_notify_url: str = ""

    database_url: str = f"sqlite:///{(BASE_DIR / 'backend' / 'mail_automation.db').as_posix()}"

    # Strictly enforces AI drafts + manual approval for all emails
    automation_level: str = "manual_approval_all"

    default_ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_redirect_uri: str = "http://localhost:8000/api/gmail/callback"
    frontend_url: str = "http://localhost:5173"
    gmail_simulation_mode: bool = True

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), str(BASE_DIR / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def gmail_oauth_configured(self) -> bool:
        return bool(self.gmail_client_id and self.gmail_client_secret)


@lru_cache
def get_settings() -> Settings:
    return Settings()
