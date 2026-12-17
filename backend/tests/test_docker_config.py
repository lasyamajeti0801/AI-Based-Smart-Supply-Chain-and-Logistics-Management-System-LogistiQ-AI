"""Tests validating Docker Compose and container build definitions."""

from pathlib import Path

import yaml


def test_docker_compose_services_and_dockerfiles() -> None:
    root = Path(__file__).resolve().parent.parent.parent
    compose = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    for required in ("postgres", "redis", "backend", "celery-worker", "frontend"):
        assert required in services
    assert (root / "backend" / "Dockerfile").is_file()
    assert (root / "frontend" / "Dockerfile").is_file()
    assert (root / "docs" / "development_setup.md").is_file()
