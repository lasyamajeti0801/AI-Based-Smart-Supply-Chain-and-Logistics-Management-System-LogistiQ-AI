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
