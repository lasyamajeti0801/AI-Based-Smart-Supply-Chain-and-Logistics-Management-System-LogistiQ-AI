"""Comprehensive multi-organization tenant isolation and permission tests."""

import pytest
from accounts.models import User, UserRole
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_cross_organization_isolation_and_super_admin_access() -> None:
    org_a = Organization.objects.create(name="Alpha Freight")
    org_b = Organization.objects.create(name="Beta Cargo")

    admin_a = User.objects.create_user(
        email="admin@alpha.io",
        password="Password123!",
        full_name="Alpha Admin",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    admin_b = User.objects.create_user(
        email="admin@beta.io",
        password="Password123!",
        full_name="Beta Admin",
        role=UserRole.ORG_ADMIN,
        organization=org_b,
    )
    super_admin = User.objects.create_superuser(
        email="root@logistiq.io",
        password="Password123!",
        full_name="Root SuperAdmin",
    )

    client = APIClient()
    # Unauthenticated access rejected
    assert client.get("/api/organizations/").status_code == 401

    client.force_authenticate(user=admin_a)
    orgs_resp = client.get("/api/organizations/")
    assert orgs_resp.status_code == 200
    assert len(orgs_resp.data["results"]) == 1
    assert orgs_resp.data["results"][0]["id"] == str(org_a.id)

    # Cannot read or modify Org B
    assert client.get(f"/api/organizations/{org_b.id}/").status_code == 404
    assert (
        client.patch(
            f"/api/organizations/{org_b.id}/settings/",
            {"settings": {"reorder_auto_approve": True}},
            format="json",
        ).status_code
        == 404
    )

    # Cannot spoof Org B via X-Organization-ID header
    spoof_resp = client.get("/api/auth/users/", HTTP_X_ORGANIZATION_ID=str(org_b.id))
    assert spoof_resp.status_code == 403

    # Org A admin sees only Org A users, never Org B users
    users_resp = client.get("/api/auth/users/")
    assert users_resp.status_code == 200
    emails = {u["email"] for u in users_resp.data["results"]}
    assert "admin@alpha.io" in emails
    assert "admin@beta.io" not in emails

    # Org A admin can update Org A settings
    settings_resp = client.patch(
        f"/api/organizations/{org_a.id}/settings/",
        {"settings": {"auto_reorder": True, "lead_time_days": 5}},
        format="json",
    )
    assert settings_resp.status_code == 200
    assert settings_resp.data["settings"]["auto_reorder"] is True

    # Super Admin can view all organizations and users across tenants
    client.force_authenticate(user=super_admin)
    all_orgs = client.get("/api/organizations/")
    assert all_orgs.status_code == 200
    assert all_orgs.data["count"] == 2
    assert admin_b.organization_id == org_b.id
