"""Celery background tasks and scheduled scanners for operational notifications."""

from __future__ import annotations

from accounts.models import User, UserRole
from celery import shared_task
from django.db.models import F
from inventory.models import InventoryItem
from shipments.eta import predict_shipment_eta
from shipments.models import Shipment, ShipmentStatus

from notifications.models import NotificationCategory, NotificationSeverity
from notifications.services import dispatch_notification


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_async_notification_task(
    self,
    *,
    recipient_id: str,
    title: str,
    message: str,
    category: str = NotificationCategory.SYSTEM,
    severity: str = NotificationSeverity.INFO,
    action_url: str = "",
) -> dict[str, object]:
    """Dispatch an individual notification reliably in the background."""
    user = User.objects.select_related("organization").filter(id=recipient_id, is_active=True).first()
    if user is None:
        return {"status": "skipped", "reason": "recipient_not_found"}

    notif = dispatch_notification(
        recipient=user,
        title=title,
        message=message,
        category=category,
        severity=severity,
        action_url=action_url,
    )
    if notif is None:
        return {"status": "suppressed"}
    return {"status": "sent", "notification_id": str(notif.id), "email_sent": notif.email_sent}


@shared_task
def scan_low_stock_alerts_task() -> dict[str, int]:
    """Periodic job scanning inventory balances at or below reorder threshold."""
    low_items = (
        InventoryItem.objects.select_related("organization", "product")
        .filter(quantity__lte=F("reorder_level") + F("reserved_quantity"))
    )
    dispatched = 0
    for item in low_items:
        recipients = User.objects.filter(
            organization=item.organization,
            role__in=[UserRole.ORG_ADMIN, UserRole.INVENTORY_MANAGER],
            is_active=True,
        )
        for user in recipients:
            notif = dispatch_notification(
                recipient=user,
                title=f"Low Stock Alert: {item.product.sku}",
                message=(
                    f"{item.product.name} @ {item.warehouse_code} has {item.available_quantity} "
                    f"available units (threshold: {item.reorder_level})."
                ),
                category=NotificationCategory.LOW_STOCK,
                severity=NotificationSeverity.WARNING,
                action_url="/stock-optimization",
            )
            if notif is not None:
                dispatched += 1
    return {"alerts_dispatched": dispatched}


@shared_task
def scan_delayed_shipments_task() -> dict[str, int]:
    """Periodic job scanning active shipments predicted to miss scheduled ETA."""
    active_shipments = Shipment.objects.select_related("organization").filter(
        status__in=[
            ShipmentStatus.PENDING,
            ShipmentStatus.IN_TRANSIT,
            ShipmentStatus.OUT_FOR_DELIVERY,
            ShipmentStatus.DELAYED,
        ]
    )
    dispatched = 0
    for ship in active_shipments:
        eta = predict_shipment_eta(ship)
        if eta.delay_risk_tier in {"DELAYED", "AT_RISK"}:
            recipients = User.objects.filter(
                organization=ship.organization,
                role__in=[UserRole.ORG_ADMIN, UserRole.WAREHOUSE_MANAGER],
                is_active=True,
            )
            for user in recipients:
                notif = dispatch_notification(
                    recipient=user,
                    title=f"Shipment {ship.tracking_number} {eta.delay_risk_tier}",
                    message=f"Estimated arrival delayed by {eta.delay_minutes} minutes.",
                    category=NotificationCategory.SHIPMENT_DELAY,
                    severity=(
                        NotificationSeverity.CRITICAL
                        if eta.delay_risk_tier == "DELAYED"
                        else NotificationSeverity.WARNING
                    ),
                    action_url="/shipments",
                )
                if notif is not None:
                    dispatched += 1
    return {"delay_alerts_dispatched": dispatched}
