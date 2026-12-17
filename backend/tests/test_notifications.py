"""Tests for notification models, feed APIs, read-state, email dispatch, and Celery jobs."""

from datetime import timedelta

import pytest
from accounts.models import User, UserRole
from django.utils import timezone
from inventory.models import InventoryItem
from notifications.models import NotificationCategory, NotificationSeverity
from notifications.services import dispatch_notification
from notifications.tasks import (
    scan_delayed_shipments_task,
    scan_low_stock_alerts_task,
    send_async_notification_task,
)
from organizations.models import Organization
from products.models import Product
from rest_framework.test import APIClient
from shipments.models import Shipment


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


@pytest.mark.django_db
def test_configurable_email_notification_dispatch(mailoutbox) -> None:
    org = Organization.objects.create(name="EmailOrg")
    user = User.objects.create_user(
        email="lead@emailorg.com",
        password="Password123!",
        full_name="Lead",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    resp = client.post(
        "/api/notifications/dispatch/",
        {
            "title": "Critical Stockout",
            "message": "SKU-X is at 0 units.",
            "category": NotificationCategory.LOW_STOCK,
            "severity": NotificationSeverity.CRITICAL,
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["notification"]["email_sent"] is True
    assert len(mailoutbox) == 1
    assert "Critical Stockout" in mailoutbox[0].subject

    # Opt out of low_stock_alerts -> next dispatch suppressed cleanly
    client.put("/api/notifications/preferences/", {"low_stock_alerts": False}, format="json")
    suppressed = client.post(
        "/api/notifications/dispatch/",
        {
            "title": "Suppressed Alert",
            "message": "Should be muted.",
            "category": NotificationCategory.LOW_STOCK,
        },
        format="json",
    )
    assert suppressed.status_code == 200
    assert suppressed.data["dispatched"] is False
    assert len(mailoutbox) == 1


@pytest.mark.django_db
def test_celery_background_tasks_and_low_stock_scanner(mailoutbox) -> None:
    org = Organization.objects.create(name="CeleryOrg")
    inv_mgr = User.objects.create_user(
        email="inv@celeryorg.com",
        password="Password123!",
        full_name="Inv Lead",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    prod = Product.objects.create(
        organization=org,
        sku="CEL-LOW-1",
        name="Thermal Sensor",
        reorder_level=25,
    )
    InventoryItem.objects.create(
        organization=org,
        product=prod,
        warehouse_code="MAIN",
        quantity=5,
        reserved_quantity=0,
        reorder_level=25,
    )

    scan_res = scan_low_stock_alerts_task.delay().get()
    assert scan_res["alerts_dispatched"] == 1
    assert len(mailoutbox) == 1
    assert "CEL-LOW-1" in mailoutbox[0].subject

    async_res = send_async_notification_task.delay(
        recipient_id=str(inv_mgr.id),
        title="Async Health Check",
        message="Celery eager verification passed.",
    ).get()
    assert async_res["status"] == "sent"


@pytest.mark.django_db
def test_notification_deduplication_isolation_and_delay_scanner(mailoutbox) -> None:
    org_a = Organization.objects.create(name="RelOrgA")
    org_b = Organization.objects.create(name="RelOrgB")
    admin_a = User.objects.create_user(
        email="ops@rega.com",
        password="Password123!",
        full_name="Ops A",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    admin_b = User.objects.create_user(
        email="ops@regb.com",
        password="Password123!",
        full_name="Ops B",
        role=UserRole.ORG_ADMIN,
        organization=org_b,
    )

    first = dispatch_notification(
        recipient=admin_a,
        title="Repeated Alert",
        message="Body 1",
        category=NotificationCategory.MAINTENANCE,
        dedupe_window_minutes=60,
    )
    dup = dispatch_notification(
        recipient=admin_a,
        title="Repeated Alert",
        message="Body 1",
        category=NotificationCategory.MAINTENANCE,
        dedupe_window_minutes=60,
    )
    assert first is not None
    assert dup is None

    # Tenant isolation: admin_b cannot view admin_a notifications
    client = APIClient()
    client.force_authenticate(user=admin_b)
    assert client.get("/api/notifications/").data["count"] == 0
    assert client.get(f"/api/notifications/{first.id}/").status_code == 404

    # Delayed shipment scanner creates critical alert for org_a
    Shipment.objects.create(
        organization=org_a,
        tracking_number="TRK-DEL-99",
        origin_name="Hub 1",
        destination_name="Hub 2",
        total_distance_km=200.0,
        remaining_distance_km=180.0,
        average_speed_kmh=45.0,
        scheduled_eta=timezone.now() + timedelta(hours=1),
    )
    res = scan_delayed_shipments_task.delay().get()
    assert res["delay_alerts_dispatched"] == 1
    assert any("TRK-DEL-99" in m.subject for m in mailoutbox)



