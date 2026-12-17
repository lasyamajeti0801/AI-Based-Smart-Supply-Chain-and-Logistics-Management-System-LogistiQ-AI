"""Tests for PostgreSQL, Redis, Celery, and environment management."""

from pathlib import Path

from config.celery import app as celery_app
from config.env import get_cache_config, get_database_config


def test_database_config_defaults_to_sqlite(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("POSTGRES_DB", raising=False)
    cfg = get_database_config(tmp_path)
    assert cfg["ENGINE"] == "django.db.backends.sqlite3"
    assert cfg["NAME"] == tmp_path / "db.sqlite3"


def test_database_config_uses_postgres_when_env_present(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("POSTGRES_DB", "logistiq_ai")
    monkeypatch.setenv("POSTGRES_USER", "logistiq_user")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5432")
    cfg = get_database_config(tmp_path)
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["NAME"] == "logistiq_ai"
    assert cfg["USER"] == "logistiq_user"
    assert cfg["HOST"] == "db"


def test_cache_config_switches_between_locmem_and_redis(monkeypatch) -> None:
    monkeypatch.delenv("REDIS_URL", raising=False)
    assert get_cache_config()["BACKEND"] == "django.core.cache.backends.locmem.LocMemCache"

    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    redis_cfg = get_cache_config()
    assert redis_cfg["BACKEND"] == "django.core.cache.backends.redis.RedisCache"
    assert redis_cfg["LOCATION"] == "redis://redis:6379/0"


def test_env_example_and_celery_app_exist() -> None:
    root = Path(__file__).resolve().parent.parent.parent
    env_example = (root / ".env.example").read_text(encoding="utf-8")
    for key in ("DJANGO_SECRET_KEY", "POSTGRES_DB", "REDIS_URL", "CELERY_BROKER_URL"):
        assert key in env_example
    assert celery_app.main == "logistiq_ai"
