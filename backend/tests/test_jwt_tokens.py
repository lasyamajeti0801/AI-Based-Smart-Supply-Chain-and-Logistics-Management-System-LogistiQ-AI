"""Tests for JWT claims, refresh token rotation, and logout blacklisting."""

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken


@pytest.mark.django_db
def test_jwt_claims_refresh_rotation_and_logout_blacklist() -> None:
    client = APIClient()
    reg_resp = client.post(
        "/api/auth/register/",
        {
            "email": "jwtuser@logistiq.io",
            "password": "StrongPassword123!",
            "full_name": "JWT Tester",
            "role": "INVENTORY_MANAGER",
            "organization_name": "JWT Supply Org",
        },
        format="json",
    )
    assert reg_resp.status_code == 201
    access_str = reg_resp.data["tokens"]["access"]
    refresh_str = reg_resp.data["tokens"]["refresh"]

    decoded = AccessToken(access_str)
    assert decoded["role"] == "INVENTORY_MANAGER"
    assert decoded["email"] == "jwtuser@logistiq.io"
    assert decoded["organization_id"] is not None

    verify_resp = client.post("/api/auth/token/verify/", {"token": access_str}, format="json")
    assert verify_resp.status_code == 200

    refresh_resp = client.post("/api/auth/token/refresh/", {"refresh": refresh_str}, format="json")
    assert refresh_resp.status_code == 200
    new_refresh = refresh_resp.data["refresh"]
    new_access = refresh_resp.data["access"]

    # Old rotated refresh token must now be blacklisted
    reused_resp = client.post("/api/auth/token/refresh/", {"refresh": refresh_str}, format="json")
    assert reused_resp.status_code == 401

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
    logout_resp = client.post("/api/auth/logout/", {"refresh": new_refresh}, format="json")
    assert logout_resp.status_code == 200

    # Logged-out refresh token must also be rejected
    after_logout = client.post("/api/auth/token/refresh/", {"refresh": new_refresh}, format="json")
    assert after_logout.status_code == 401
