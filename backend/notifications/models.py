"""In-app notification, alert severity, and user preference database models."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from organizations.models import Organization


class NotificationCategory(models.TextChoices):
    LOW_STOCK = "LOW_STOCK", "Low Stock Alert"
    SHIPMENT_DELAY = "SHIPMENT_DELAY", "Shipment Delay"
    PROCUREMENT = "PROCUREMENT", "Procurement Approval"
    MAINTENANCE = "MAINTENANCE", "Fleet Maintenance"
    SUPPLIER_RISK = "SUPPLIER_RISK", "Supplier Risk"
    SYSTEM = "SYSTEM", "System"


class NotificationSeverity(models.TextChoices):
    INFO = "INFO", "Info"
    WARNING = "WARNING", "Warning"
    CRITICAL = "CRITICAL", "Critical"


class Notification(models.Model):
    """Per-user or organization-scoped notification alert."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    category = models.CharField(
        max_length=30,
        choices=NotificationCategory.choices,
        default=NotificationCategory.SYSTEM,
        db_index=True,
    )
    severity = models.CharField(
        max_length=20,
        choices=NotificationSeverity.choices,
        default=NotificationSeverity.INFO,
    )
    action_url = models.CharField(max_length=255, blank=True, default="")
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    email_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "recipient", "is_read"]),
        ]


class NotificationPreference(models.Model):
    """Channel and alert-category preferences per user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    in_app_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=True)
    low_stock_alerts = models.BooleanField(default=True)
    shipment_delay_alerts = models.BooleanField(default=True)
    maintenance_alerts = models.BooleanField(default=True)
    supplier_risk_alerts = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
