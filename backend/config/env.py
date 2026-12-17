"""Typed environment and infrastructure configuration helpers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


def load_environment(project_root: Path) -> None:
    """Load variables from .env if present without overriding OS environment."""
    env_file = project_root / ".env"
    if env_file.is_file():
        load_dotenv(env_file, override=False)


def get_database_config(base_dir: Path) -> dict[str, Any]:
    """Return PostgreSQL config when POSTGRES_DB is set, otherwise SQLite."""
    pg_name = os.getenv("POSTGRES_DB", "").strip()
    if pg_name:
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": pg_name,
            "USER": os.getenv("POSTGRES_USER", "postgres"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(os.getenv("POSTGRES_CONN_MAX_AGE", "60")),
        }
    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": base_dir / "db.sqlite3",
    }


def get_cache_config() -> dict[str, Any]:
    """Return Redis cache backend when REDIS_URL is configured, else LocMemCache."""
    redis_url = os.getenv("REDIS_URL", "").strip()
    if redis_url:
        return {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": redis_url,
        }
    return {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "logistiq-local-cache",
    }
