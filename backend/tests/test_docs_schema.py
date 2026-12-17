"""Verification test for OpenAPI schema generation and documentation completeness."""

from pathlib import Path

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_openapi_schema_and_docs_completeness() -> None:
    root = Path(__file__).resolve().parents[2]
    for rel in [
        "README.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "docs/architecture.md",
        "docs/api_reference.md",
        "docs/user_manual.md",
        "docs/development_setup.md",
    ]:
        doc = root / rel
        assert doc.exists(), f"Missing doc: {rel}"
        assert len(doc.read_text(encoding="utf-8").strip()) > 100

    client = APIClient()
    schema_resp = client.get("/api/schema/")
    assert schema_resp.status_code == 200
    assert b"LogistiQ AI API" in schema_resp.content
