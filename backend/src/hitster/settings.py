"""Application configuration loaded from environment variables and .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]


class AppSettings(BaseSettings):
    """Typed runtime configuration for the Hitster server."""

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    spotify_client_id: str = Field(default="")
    spotify_client_secret: str = Field(default="")
    spotify_redirect_uri: str = Field(default="http://127.0.0.1:8000/api/auth/callback")
    frontend_base_url: str = Field(default="http://127.0.0.1:8000")

    app_host: str = Field(default="127.0.0.1")
    app_port: int = Field(default=8000, ge=1, le=65535)
    snippet_duration_seconds: int = Field(default=30, ge=5, le=120)

    database_path: Path = Field(default=PROJECT_ROOT / "data" / "hitster.db")
    curated_playlists_path: Path = Field(
        default=BACKEND_ROOT / "config" / "curated_playlists.json"
    )
    frontend_dist_path: Path = Field(default=PROJECT_ROOT / "frontend" / "dist")

    @property
    def resolved_database_path(self) -> Path:
        if self.database_path.is_absolute():
            return self.database_path
        return (BACKEND_ROOT / self.database_path).resolve()

    @property
    def sqlite_async_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.resolved_database_path}"

    @property
    def is_spotify_configured(self) -> bool:
        return bool(
            self.spotify_client_id
            and self.spotify_client_secret
            and self.spotify_client_id != "your_spotify_client_id_here"
        )


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached singleton settings instance."""
    return AppSettings()
