"""Configurable notification dispatcher with preference enforcement and deduplication."""

from __future__ import annotations

from datetime import timedelta

from accounts.models import User
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from notifications.models import (
    Notification,
    NotificationCategory,
    NotificationPreference,
    NotificationSeverity,
)

CATEGORY_PREF_FIELD: dict[str, str] = {
    NotificationCategory.LOW_STOCK: "low_stock_alerts",
    NotificationCategory.SHIPMENT_DELAY: "shipment_delay_alerts",
    NotificationCategory.MAINTENANCE: "maintenance_alerts",
    NotificationCategory.SUPPLIER_RISK: "supplier_risk_alerts",
}


@transaction.atomic
def dispatch_notification(
    *,
    recipient: User,
    title: str,
    message: str,
    category: str = NotificationCategory.SYSTEM,
    severity: str = NotificationSeverity.INFO,
    action_url: str = "",
    dedupe_window_minutes: int = 0,
) -> Notification | None:
    """Create in-app notification and dispatch email honoring preferences and dedupe window."""
    if recipient.organization is None:
        return None

    pref, _ = NotificationPreference.objects.get_or_create(
        user=recipient,
        defaults={"organization": recipient.organization},
    )

    cat_field = CATEGORY_PREF_FIELD.get(category)
    if cat_field and not getattr(pref, cat_field, True):
        return None

    if not pref.in_app_enabled and not pref.email_enabled:
        return None

    if dedupe_window_minutes > 0:
        cutoff = timezone.now() - timedelta(minutes=dedupe_window_minutes)
        if Notification.objects.filter(
            recipient=recipient,
            title=title,
            category=category,
            is_read=False,
            created_at__gte=cutoff,
        ).exists():
            return None

    notif = Notification.objects.create(
        organization=recipient.organization,
        recipient=recipient,
        title=title,
        message=message,
        category=category,
        severity=severity,
        action_url=action_url,
        is_read=not pref.in_app_enabled,
    )

    if pref.email_enabled and recipient.email:
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "alerts@logistiq.ai")
        delivered = send_mail(
            subject=f"[LogistiQ AI - {severity}] {title}",
            message=message,
            from_email=from_email,
            recipient_list=[recipient.email],
            fail_silently=False,
        )
        if delivered > 0:
            notif.email_sent = True
            notif.save(update_fields=["email_sent"])

    return notif
