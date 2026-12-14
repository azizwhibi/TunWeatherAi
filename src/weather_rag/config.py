"""Validated environment configuration."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ConfigurationError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str
    openrouter_model: str
    openrouter_base_url: str
    openrouter_site_url: str
    openrouter_app_name: str
    embedding_model: str
    retrieval_k: int
    open_meteo_forecast_url: str
    open_meteo_archive_url: str
    update_timezone: str
    max_data_age_hours: int
    pdf_dir: Path
    faiss_dir: Path
    cache_dir: Path
    manifest_path: Path
    git_remote: str
    graphify_output_dir: Path

    @property
    def has_openrouter_key(self) -> bool:
        return bool(self.openrouter_api_key.strip())


def _resolve_path(value: str, root: Path) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (root / path)


def _build_env(env_file: Path | str | None, env: Mapping[str, str] | None) -> Mapping[str, str]:
    if env is not None:
        return env
    values: dict[str, str] = dict(os.environ)
    path = Path(env_file) if env_file is not None else PROJECT_ROOT / ".env"
    if path.exists():
        for key, value in dotenv_values(path).items():
            if value is not None and key not in values:
                values[key] = value
    return values


def _int_value(values: Mapping[str, str], key: str, default: int, minimum: int = 1) -> int:
    raw = values.get(key, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{key} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ConfigurationError(f"{key} must be >= {minimum}, got {value}")
    return value


def load_settings(
    env_file: Path | str | None = None,
    env: Mapping[str, str] | None = None,
    root: Path | None = None,
) -> Settings:
    base = root or PROJECT_ROOT
    values = _build_env(env_file, env)
    return Settings(
        openrouter_api_key=values.get("OPENROUTER_API_KEY", "").strip(),
        openrouter_model=values.get(
            "OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free"
        ).strip(),
        openrouter_base_url=values.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip(),
        openrouter_site_url=values.get("OPENROUTER_SITE_URL", "http://localhost:8501").strip(),
        openrouter_app_name=values.get("OPENROUTER_APP_NAME", "Tunisia Weather RAG").strip(),
        embedding_model=values.get(
            "EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        ).strip(),
        retrieval_k=_int_value(values, "RETRIEVAL_K", 4),
        open_meteo_forecast_url=values.get(
            "OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast"
        ).strip(),
        open_meteo_archive_url=values.get(
            "OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive"
        ).strip(),
        update_timezone=values.get("UPDATE_TIMEZONE", "Africa/Tunis").strip(),
        max_data_age_hours=_int_value(values, "MAX_DATA_AGE_HOURS", 36),
        pdf_dir=_resolve_path(values.get("PDF_DIR", "data/source"), base),
        faiss_dir=_resolve_path(values.get("FAISS_DIR", "data/faiss_index"), base),
        cache_dir=_resolve_path(values.get("CACHE_DIR", "data/cache"), base),
        manifest_path=_resolve_path(values.get("MANIFEST_PATH", "data/manifest.json"), base),
        git_remote=values.get("GIT_REMOTE", "origin").strip(),
        graphify_output_dir=_resolve_path(
            values.get("GRAPHIFY_OUTPUT_DIR", "graphify-out"), base
        ),
    )


def require_openrouter_key(settings: Settings) -> str:
    if not settings.has_openrouter_key:
        raise ConfigurationError(
            "OPENROUTER_API_KEY is not set. Add it to .env before asking the chatbot a question."
        )
    return settings.openrouter_api_key


def load_manifest(path: Path) -> dict | None:
    if not path.exists():
        return None
    import json

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def manifest_age_hours(manifest: Mapping[str, object] | None, now: datetime | None = None) -> float | None:
    if not manifest:
        return None
    generated_at = manifest.get("generated_at")
    if not isinstance(generated_at, str):
        return None
    try:
        timestamp = datetime.fromisoformat(generated_at)
    except ValueError:
        return None
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    return max(0.0, (current - timestamp).total_seconds() / 3600.0)


def is_manifest_stale(manifest: Mapping[str, object] | None, max_age_hours: int, now: datetime | None = None) -> bool:
    age = manifest_age_hours(manifest, now)
    return age is None or age > max_age_hours
