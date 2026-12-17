"""Security, audit logging, rate limiting, upload validation, and header tests."""

import pytest
from accounts.models import User, UserRole
from audit.models import AuditLog
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_audit_logging_captures_sensitive_mutations_and_rbac() -> None:
    org = Organization.objects.create(name="SecOrg")
    admin = User.objects.create_user(
        email="secadmin@secorg.com",
        password="Password123!",
        full_name="Sec Admin",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    customer = User.objects.create_user(
        email="cust@secorg.com",
        password="Password123!",
        full_name="Cust",
        role=UserRole.CUSTOMER,
        organization=org,
    )

    client = APIClient()
    client.force_authenticate(user=admin)

    # Sensitive mutation: creating a supplier via API
    sup_resp = client.post(
        "/api/suppliers/",
        {"name": "SecSupplier", "code": "SEC-1", "contact_email": "s@sec.com"},
        format="json",
    )
    assert sup_resp.status_code == 201

    assert AuditLog.objects.filter(
        organization=org,
        actor=admin,
        resource_path="/api/suppliers/",
        http_method="POST",
    ).exists()

    logs_resp = client.get("/api/audit/")
    assert logs_resp.status_code == 200
    assert logs_resp.data["count"] >= 1

    # Customer cannot read audit logs
    client.force_authenticate(user=customer)
    assert client.get("/api/audit/").status_code == 403
