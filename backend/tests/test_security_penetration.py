"""Security penetration tests: JWT integrity, privilege escalation, IDOR, and audit immutability."""

import pytest
from accounts.models import User, UserRole
from audit.models import AuditLog
from organizations.models import Organization
from products.barcodes import render_barcode_svg
from rest_framework.test import APIClient
from suppliers.models import Supplier


@pytest.mark.django_db
def test_jwt_tampering_idor_and_audit_immutability() -> None:
    org_a = Organization.objects.create(name="PenAlpha")
    org_b = Organization.objects.create(name="PenBeta")
    admin_a = User.objects.create_user(
        email="a@pen.io",
        password="Password123!",
        full_name="Admin A",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    customer_b = User.objects.create_user(
        email="custb@pen.io",
        password="Password123!",
        full_name="Cust B",
        role=UserRole.CUSTOMER,
        organization=org_b,
    )
    sup_a = Supplier.objects.create(
        organization=org_a,
        name="Secret Vendor",
        code="SV-1",
        contact_email="sv@pen.io",
    )

    # 1. Tampered / malformed bearer JWT is rejected with 401
    anon_client = APIClient()
    anon_client.credentials(HTTP_AUTHORIZATION="Bearer eyJhbGciOiJIUzI1NiJ9.tampered.sig")
    assert anon_client.get("/api/suppliers/").status_code == 401

    # 2. Privilege escalation via /api/auth/me/ cannot elevate role to SUPER_ADMIN
    client_b = APIClient()
    client_b.force_authenticate(user=customer_b)
    me_patch = client_b.patch(
        "/api/auth/me/",
        {"role": UserRole.SUPER_ADMIN, "full_name": "Cust B Updated"},
        format="json",
    )
    assert me_patch.status_code in {200, 400, 405}
    customer_b.refresh_from_db()
    assert customer_b.role == UserRole.CUSTOMER

    # 3. Cross-tenant IDOR on supplier detail & mutation blocked
    admin_client = APIClient()
    admin_client.force_authenticate(user=admin_a)
    assert admin_client.get(f"/api/suppliers/{sup_a.id}/").status_code == 200

    admin_b = User.objects.create_user(
        email="b@pen.io",
        password="Password123!",
        full_name="Admin B",
        role=UserRole.ORG_ADMIN,
        organization=org_b,
    )
    client_b_admin = APIClient()
    client_b_admin.force_authenticate(user=admin_b)
    assert client_b_admin.get(f"/api/suppliers/{sup_a.id}/").status_code == 404
    assert client_b_admin.delete(f"/api/suppliers/{sup_a.id}/").status_code == 404

    # 4. Audit logs cannot be forged or deleted via API (405 Method Not Allowed)
    log = AuditLog.objects.create(
        organization=org_b,
        actor=admin_b,
        action="TEST",
        resource_path="/api/test/",
    )
    assert client_b_admin.post("/api/audit/", {"action": "FORGED"}, format="json").status_code == 405
    assert client_b_admin.delete(f"/api/audit/{log.id}/").status_code == 405

    # 5. SVG barcode label escapes potentially malicious HTML characters
    svg = render_barcode_svg("SKU123", label='<script>alert("xss")</script>')
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg
