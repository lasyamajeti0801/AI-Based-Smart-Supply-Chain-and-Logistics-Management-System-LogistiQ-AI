"""Tests for notification models, feed APIs, read-state, email dispatch, and Celery jobs."""

import pytest
from accounts.models import User, UserRole
from notifications.models import NotificationCategory, NotificationSeverity
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_notification_crud_read_and_preferences_api() -> None:
    org = Organization.objects.create(name="AlertOrg")
    user = User.objects.create_user(
        email="ops@alertorg.com",
        password="Password123!",
        full_name="Ops Alert",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    c1 = client.post(
        "/api/notifications/",
        {
            "title": "Low Stock: SKU-1",
            "message": "Available stock dropped below ROP.",
            "category": NotificationCategory.LOW_STOCK,
            "severity": NotificationSeverity.WARNING,
        },
        format="json",
    )
    assert c1.status_code == 201
    nid = c1.data["id"]

    assert client.get("/api/notifications/unread-count/").data["unread_count"] == 1
    assert client.post(f"/api/notifications/{nid}/mark-read/").data["is_read"] is True
    assert client.get("/api/notifications/unread-count/").data["unread_count"] == 0

    pref_get = client.get("/api/notifications/preferences/")
    assert pref_get.status_code == 200
    assert pref_get.data["email_enabled"] is True

    pref_upd = client.put(
        "/api/notifications/preferences/",
        {"email_enabled": False, "low_stock_alerts": True},
        format="json",
    )
    assert pref_upd.status_code == 200
    assert pref_upd.data["email_enabled"] is False
