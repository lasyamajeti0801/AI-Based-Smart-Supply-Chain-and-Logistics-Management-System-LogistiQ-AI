"""Tests for Super Admin dashboard API and RBAC protection."""

import pytest
from accounts.models import User, UserRole
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_super_admin_dashboard_requires_super_admin_role() -> None:
    org = Organization.objects.create(name="Dashboard Org")
    org_admin = User.objects.create_user(
        email="org@dash.io",
        password="Password123!",
        full_name="Org Admin",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    super_admin = User.objects.create_superuser(
        email="super@dash.io",
        password="Password123!",
        full_name="Super Admin",
    )

    client = APIClient()
    client.force_authenticate(user=org_admin)
    assert client.get("/api/dashboards/super-admin/").status_code == 403

    client.force_authenticate(user=super_admin)
    resp = client.get("/api/dashboards/super-admin/")
    assert resp.status_code == 200
    assert resp.data["kpis"]["total_organizations"] == 1
    assert resp.data["kpis"]["total_users"] == 2


@pytest.mark.django_db
def test_org_admin_dashboard_isolated_to_organization() -> None:
    org_a = Organization.objects.create(name="Org Alpha")
    org_b = Organization.objects.create(name="Org Beta")
    admin_a = User.objects.create_user(
        email="admin@alpha.test",
        password="Password123!",
        full_name="Alpha Admin",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    User.objects.create_user(
        email="member@beta.test",
        password="Password123!",
        full_name="Beta Member",
        role=UserRole.ANALYST,
        organization=org_b,
    )
    analyst_a = User.objects.create_user(
        email="analyst@alpha.test",
        password="Password123!",
        full_name="Alpha Analyst",
        role=UserRole.ANALYST,
        organization=org_a,
    )

    client = APIClient()
    client.force_authenticate(user=analyst_a)
    assert client.get("/api/dashboards/org-admin/").status_code == 403

    client.force_authenticate(user=admin_a)
    resp = client.get("/api/dashboards/org-admin/")
    assert resp.status_code == 200
    assert resp.data["organization"]["name"] == "Org Alpha"
    assert resp.data["kpis"]["total_members"] == 2
    member_emails = {m["email"] for m in resp.data["members"]}
    assert "member@beta.test" not in member_emails
