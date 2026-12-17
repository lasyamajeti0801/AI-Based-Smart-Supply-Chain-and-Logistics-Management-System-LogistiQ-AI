"""Security, audit logging, rate limiting, upload validation, and header tests."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from accounts.models import User, UserRole
from audit.models import AuditLog
from config.upload_security import ALLOWED_TABULAR_EXTENSIONS, validate_uploaded_file
from config.validators import sanitize_csv_cell, sanitize_text_input, validate_safe_identifier
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from organizations.models import Organization
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework.throttling import UserRateThrottle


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


@pytest.mark.django_db
def test_api_rate_limiting_and_input_validation() -> None:
    cache.clear()
    org = Organization.objects.create(name="RateOrg")
    user = User.objects.create_user(
        email="rate@rateorg.com",
        password="Password123!",
        full_name="Rate User",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    with override_settings(
        REST_FRAMEWORK={
            "DEFAULT_AUTHENTICATION_CLASSES": (
                "rest_framework_simplejwt.authentication.JWTAuthentication",
            ),
            "DEFAULT_PERMISSION_CLASSES": (
                "rest_framework.permissions.IsAuthenticated",
                "organizations.middleware.TenantHeaderPermission",
            ),
            "DEFAULT_THROTTLE_CLASSES": ("rest_framework.throttling.UserRateThrottle",),
            "DEFAULT_THROTTLE_RATES": {"user": "2/min"},
        }
    ):
        # Reload rate cache on throttle class
        UserRateThrottle.THROTTLE_RATES["user"] = "2/min"
        assert client.get("/api/suppliers/").status_code == 200
        assert client.get("/api/suppliers/").status_code == 200
        throttled = client.get("/api/suppliers/")
        assert throttled.status_code == 429

    # Restore throttle table for subsequent tests
    UserRateThrottle.THROTTLE_RATES["user"] = "600/min"
    cache.clear()

    # Input validation & XSS / formula-injection protection
    with pytest.raises(ValidationError):
        sanitize_text_input("<script>alert(1)</script>")
    with pytest.raises(ValidationError):
        validate_safe_identifier("../etc/passwd")
    assert sanitize_csv_cell("=CMD('calc')") == "'=CMD('calc')"
    assert validate_safe_identifier("SKU-2026_A") == "SKU-2026_A"


@pytest.mark.django_db
def test_secure_file_upload_and_tenant_data_protection() -> None:
    # Reject unsafe executable upload
    exe_file = SimpleUploadedFile("payload.exe", b"MZ\x90\x00evil")
    with pytest.raises(ValidationError):
        validate_uploaded_file(exe_file)

    # Reject spoofed PDF without %PDF magic bytes
    bad_pdf = SimpleUploadedFile("contract.pdf", b"not-actually-pdf")
    with pytest.raises(ValidationError):
        validate_uploaded_file(bad_pdf)

    # Reject path traversal filename when raw name bypasses Django's property normalization
    trav = SimpleNamespace(name="../secret.csv", size=12)
    with pytest.raises(ValidationError):
        validate_uploaded_file(trav, allowed_extensions=ALLOWED_TABULAR_EXTENSIONS)

    # Accept valid CSV upload
    good_csv = SimpleUploadedFile("sales.csv", b"date,sku,quantity_sold\n2026-01-01,SKU1,10\n")
    assert validate_uploaded_file(good_csv, allowed_extensions=ALLOWED_TABULAR_EXTENSIONS) == "sales.csv"

    # Cross-tenant data protection on forecast runs & audit endpoint
    org_a = Organization.objects.create(name="ProtA")
    org_b = Organization.objects.create(name="ProtB")
    admin_b = User.objects.create_user(
        email="b@protb.com",
        password="Password123!",
        full_name="Admin B",
        role=UserRole.ORG_ADMIN,
        organization=org_b,
    )
    AuditLog.objects.create(
        organization=org_a,
        actor_email="secret@prota.com",
        action="POST:sensitive",
        resource_path="/api/orders/",
    )

    client = APIClient()
    client.force_authenticate(user=admin_b)
    # Tenant header mismatch blocked
    assert client.get("/api/audit/", HTTP_X_ORGANIZATION_ID=str(org_a.id)).status_code == 403
    # Normal query only returns org_b logs (0)
    assert client.get("/api/audit/").data["count"] == 0


@pytest.mark.django_db
def test_security_headers_and_secret_hygiene() -> None:
    client = APIClient()
    health = client.get("/api/health/")
    assert health.status_code == 200
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in health.headers
    assert "Referrer-Policy" in health.headers

    repo_root = Path(__file__).resolve().parents[2]
    assert (repo_root / "SECURITY.md").exists()
    assert (repo_root / ".env.example").exists()
    assert not (repo_root / ".env").exists()



