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


@pytest.mark.django_db
def test_warehouse_and_inventory_dashboards_enforce_capabilities() -> None:
    org = Organization.objects.create(name="Ops Org")
    wh_mgr = User.objects.create_user(
        email="wh@ops.test",
        password="Password123!",
        full_name="Warehouse Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    inv_mgr = User.objects.create_user(
        email="inv@ops.test",
        password="Password123!",
        full_name="Inventory Manager",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    customer = User.objects.create_user(
        email="cust@ops.test",
        password="Password123!",
        full_name="Customer",
        role=UserRole.CUSTOMER,
        organization=org,
    )

    client = APIClient()
    client.force_authenticate(user=customer)
    assert client.get("/api/dashboards/warehouse-manager/").status_code == 403
    assert client.get("/api/dashboards/inventory-manager/").status_code == 403

    client.force_authenticate(user=wh_mgr)
    wh_resp = client.get("/api/dashboards/warehouse-manager/")
    assert wh_resp.status_code == 200
    assert wh_resp.data["organization_name"] == "Ops Org"

    client.force_authenticate(user=inv_mgr)
    inv_resp = client.get("/api/dashboards/inventory-manager/")
    assert inv_resp.status_code == 200
    assert inv_resp.data["kpis"]["default_reorder_threshold"] == 25


@pytest.mark.django_db
def test_supplier_customer_and_delivery_agent_dashboards() -> None:
    org = Organization.objects.create(name="Partner Org")
    supplier = User.objects.create_user(
        email="sup@partner.test",
        password="Password123!",
        full_name="Supplier User",
        role=UserRole.SUPPLIER,
        organization=org,
    )
    customer = User.objects.create_user(
        email="cust@partner.test",
        password="Password123!",
        full_name="Customer User",
        role=UserRole.CUSTOMER,
        organization=org,
    )
    agent = User.objects.create_user(
        email="agent@partner.test",
        password="Password123!",
        full_name="Delivery Agent",
        role=UserRole.DELIVERY_AGENT,
        organization=org,
    )

    client = APIClient()
    client.force_authenticate(user=supplier)
    assert client.get("/api/dashboards/supplier/").status_code == 200
    assert client.get("/api/dashboards/customer/").status_code == 403

    client.force_authenticate(user=customer)
    assert client.get("/api/dashboards/customer/").status_code == 200
    assert client.get("/api/dashboards/delivery-agent/").status_code == 403

    client.force_authenticate(user=agent)
    assert client.get("/api/dashboards/delivery-agent/").status_code == 200
    assert client.get("/api/dashboards/supplier/").status_code == 403


@pytest.mark.django_db
def test_analyst_dashboard_returns_domain_summary() -> None:
    org = Organization.objects.create(name="Analytics Corp")
    analyst = User.objects.create_user(
        email="analyst@analytics.test",
        password="Password123!",
        full_name="Lead Analyst",
        role=UserRole.ANALYST,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=analyst)
    resp = client.get("/api/dashboards/analyst/")
    assert resp.status_code == 200
    assert resp.data["kpis"]["active_users"] == 1
    assert len(resp.data["domain_summary"]) == 6
