"""Security, audit logging, rate limiting, upload validation, and header tests."""

import pytest
from accounts.models import User, UserRole
from audit.models import AuditLog
from config.validators import sanitize_csv_cell, sanitize_text_input, validate_safe_identifier
from django.core.cache import cache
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

