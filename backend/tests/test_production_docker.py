"""Verification tests for production Docker, Nginx, and CI/CD configurations."""

from pathlib import Path


def test_production_docker_and_ci_artifacts_exist() -> None:
    root = Path(__file__).resolve().parents[2]
    compose_prod = root / "docker-compose.prod.yml"
    assert compose_prod.exists()
    text = compose_prod.read_text(encoding="utf-8")
    assert "celery-beat:" in text
    assert "frontend-proxy:" in text
    assert "config.settings.prod" in text

    assert (root / "backend" / "Dockerfile.prod").exists()
    assert (root / "frontend" / "Dockerfile.prod").exists()
    nginx_conf = root / "infrastructure" / "nginx" / "default.conf"
    assert nginx_conf.exists()
    assert "/ws/" in nginx_conf.read_text(encoding="utf-8")

    ci_template = root / "infrastructure" / "ci" / "ci.yml"
    assert ci_template.exists()
    ci_text = ci_template.read_text(encoding="utf-8")
    assert "pytest" in ci_text
    assert "npm run build" in ci_text
