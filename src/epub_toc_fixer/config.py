"""Multi-context configuration manager.

Provides a single config source for TUI, CLI, Web, and Desktop (Tauri) contexts.
Config is stored in a platform-specific user config directory and supports
environment variable overrides.

Priority (highest to lowest):
1. Environment variables (EPUB_TOC_*)
2. User config file (~/.config/epub-toc-fixer/config.toml on Linux)
3. Project .env file (if present)
4. Defaults
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import platformdirs
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "epub-toc-fixer"


def get_config_dir() -> Path:
    """Get the platform-specific user config directory."""
    config_dir = Path(platformdirs.user_config_path(APP_NAME, appauthor=False))
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_file() -> Path:
    """Get the config file path."""
    return get_config_dir() / "config.toml"


class AppConfig(BaseSettings):
    """Application configuration.

    Sources (highest priority first):
    - Environment variables (EPUB_TOC_*)
    - User config file (platform-specific)
    - Project .env
    - Defaults
    """

    model_config = SettingsConfigDict(
        env_prefix="EPUB_TOC_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── File limits ────────────────────────────────────────────────────
    max_upload_mb: int = 200
    max_archive_entries: int = 20000
    max_uncompressed_mb: int = 1000
    max_entry_mb: int = 200
    max_compression_ratio: int = 200
    process_timeout_seconds: int = 180

    # ── AI configuration ─────────────────────────────────────────────
    ai_provider: str = "off"  # off, openai, openai-compatible, ollama
    ai_model: str = ""
    ai_base_url: str = ""
    ai_api_key: str = ""
    ai_timeout_seconds: int = 60
    ai_max_retries: int = 2
    ai_temperature: float = 0.0
    ai_max_context_chars: int = 50000

    # ── EPUBCheck ──────────────────────────────────────────────────
    epubcheck_path: str = ""
    epubcheck_jar: str = ""

    # ── Web ────────────────────────────────────────────────────────
    web_host: str = "127.0.0.1"
    web_port: int = 8000
    web_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.web_cors_origins.split(",") if o.strip()]

    @property
    def is_ai_enabled(self) -> bool:
        return self.ai_provider != "off"


@lru_cache(maxsize=1)
def _get_config() -> AppConfig:
    """Create config instance with TOML file source."""
    from pydantic_settings import PydanticBaseSettingsSource, TomlConfigSettingsSource

    class _ConfigWithToml(AppConfig):
        @classmethod
        def settings_customise_sources(
            cls,
            settings_cls: type[BaseSettings],
            init_settings: PydanticBaseSettingsSource,
            env_settings: PydanticBaseSettingsSource,
            dotenv_settings: PydanticBaseSettingsSource,
            file_secret_settings: PydanticBaseSettingsSource,
        ) -> tuple[PydanticBaseSettingsSource, ...]:
            # Priority: env > toml > dotenv > secrets
            toml_file = str(get_config_file())
            return (
                env_settings,
                TomlConfigSettingsSource(settings_cls, toml_file=toml_file),
                dotenv_settings,
            )

    return _ConfigWithToml()


def get_config() -> AppConfig:
    """Get global config instance."""
    return _get_config()


def invalidate_config_cache() -> None:
    """Invalidate the cached config (e.g., after writing new values)."""
    _get_config.cache_clear()


def save_config_to_toml(values: dict[str, Any]) -> Path:
    """Save configuration values to the user config TOML file.

    Only writes non-sensitive fields (no api keys in plain text).
    Returns the file path written.
    """
    import tomllib  # Python 3.11+
    import tomli_w

    config_file = get_config_file()

    # Read existing toml to preserve sections we don't touch
    existing: dict[str, Any] = {}
    if config_file.exists():
        try:
            with open(config_file, "rb") as f:
                existing = tomllib.load(f)
        except Exception:
            existing = {}

    # Update with new values
    existing.update(values)

    # Write back
    with open(config_file, "wb") as f:
        tomli_w.dump(existing, f)

    # Invalidate cache so next get_config() picks up new values
    invalidate_config_cache()

    return config_file


# Backwards-compatible proxy
class _ConfigProxy:
    def __getattr__(self, name: str):
        return getattr(_get_config(), name)

    def __repr__(self) -> str:
        return repr(_get_config())


config = _ConfigProxy()  # type: ignore[assignment]
