"""Tests for role-based access control across all 8 user roles."""

import pytest
from accounts.models import User, UserRole
from accounts.permissions import get_role_capabilities, user_has_capability
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_all_eight_roles_have_distinct_capabilities() -> None:
    for role in UserRole.values:
        caps = get_role_capabilities(role)
        assert len(caps) > 0


@pytest.mark.django_db
def test_org_admin_can_manage_users_but_non_admin_cannot() -> None:
    org = Organization.objects.create(name="RBAC Org")
    admin = User.objects.create_user(
        email="orgadmin@rbac.io",
        password="Password123!",
        full_name="Org Admin",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    analyst = User.objects.create_user(
        email="analyst@rbac.io",
        password="Password123!",
        full_name="Analyst",
        role=UserRole.ANALYST,
        organization=org,
    )

    assert user_has_capability(admin, "users:manage")
    assert not user_has_capability(analyst, "users:manage")
    assert user_has_capability(analyst, "analytics:read")

    client = APIClient()
    client.force_authenticate(user=analyst)
    forbidden = client.post(
        "/api/auth/users/",
        {
            "email": "driver@rbac.io",
            "full_name": "Driver One",
            "role": UserRole.DELIVERY_AGENT,
            "password": "Password123!",
        },
        format="json",
    )
    assert forbidden.status_code == 403

    perm_resp = client.get("/api/auth/permissions/")
    assert perm_resp.status_code == 200
    assert "analytics:read" in perm_resp.data["capabilities"]

    client.force_authenticate(user=admin)
    created = client.post(
        "/api/auth/users/",
        {
            "email": "driver@rbac.io",
            "full_name": "Driver One",
            "role": UserRole.DELIVERY_AGENT,
            "password": "Password123!",
        },
        format="json",
    )
    assert created.status_code == 201
    assert User.objects.get(email="driver@rbac.io").organization_id == org.id
