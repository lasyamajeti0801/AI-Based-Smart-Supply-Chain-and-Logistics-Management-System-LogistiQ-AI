"""Tests for user registration, login, and profile retrieval."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_register_with_new_organization_and_login() -> None:
    client = APIClient()
    register_resp = client.post(
        "/api/auth/register/",
        {
            "email": "admin@acme-logistics.com",
            "password": "StrongPassword123!",
            "full_name": "Acme Admin",
            "role": "ORG_ADMIN",
            "organization_name": "Acme Logistics",
        },
        format="json",
    )
    assert register_resp.status_code == 201
    assert register_resp.data["user"]["email"] == "admin@acme-logistics.com"
    assert register_resp.data["user"]["organization"]["name"] == "Acme Logistics"
    assert "access" in register_resp.data["tokens"]

    login_resp = client.post(
        "/api/auth/login/",
        {
            "email": "admin@acme-logistics.com",
            "password": "StrongPassword123!",
        },
        format="json",
    )
    assert login_resp.status_code == 200
    token = login_resp.data["tokens"]["access"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    me_resp = client.get("/api/auth/me/")
    assert me_resp.status_code == 200
    assert me_resp.data["role"] == "ORG_ADMIN"


@pytest.mark.django_db
def test_login_rejects_invalid_credentials() -> None:
    client = APIClient()
    resp = client.post(
        "/api/auth/login/",
        {"email": "missing@example.com", "password": "wrongpassword"},
        format="json",
    )
    assert resp.status_code == 400
    assert resp.data["success"] is False
