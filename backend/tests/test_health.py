"""Tests for Django backend foundation, healthcheck, and OpenAPI schema."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint() -> None:
    client = APIClient()
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.data["status"] == "healthy"
    assert response.data["database"] == "connected"


@pytest.mark.django_db
def test_api_root_and_openapi_schema() -> None:
    client = APIClient()
    root_resp = client.get("/api/")
    assert root_resp.status_code == 200
    assert root_resp.data["name"] == "LogistiQ AI API"

    schema_resp = client.get("/api/schema/")
    assert schema_resp.status_code == 200
