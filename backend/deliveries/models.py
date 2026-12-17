"""Delivery, assignment, and proof-of-delivery models."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from orders.models import SalesOrder
from organizations.models import Organization
from warehouses.models import Warehouse


class DeliveryStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    ASSIGNED = "ASSIGNED", "Assigned"
    PICKED_UP = "PICKED_UP", "Picked Up"
    IN_TRANSIT = "IN_TRANSIT", "In Transit"
    DELIVERED = "DELIVERED", "Delivered"
    FAILED = "FAILED", "Failed"
    CANCELLED = "CANCELLED", "Cancelled"


class Delivery(models.Model):
    """Last-mile or B2B delivery fulfillment record."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="deliveries",
    )
    delivery_number = models.CharField(max_length=64)
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deliveries",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deliveries",
    )
    recipient_name = models.CharField(max_length=200)
    destination_address = models.TextField()
    destination_lat = models.FloatField(null=True, blank=True)
    destination_lng = models.FloatField(null=True, blank=True)
    scheduled_window_start = models.DateTimeField()
    scheduled_window_end = models.DateTimeField()
    actual_delivered_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.SCHEDULED,
        db_index=True,
    )
    distance_km = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "deliveries"
        ordering = ["-scheduled_window_start"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "delivery_number"],
                name="uniq_delivery_org_number",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.delivery_number} ({self.status})"


class DeliveryAssignment(models.Model):
    """Assignment of a delivery to a delivery agent."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="delivery_assignments",
    )
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_deliveries",
    )
    vehicle_label = models.CharField(max_length=80, blank=True, default="")
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dispatched_deliveries",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-assigned_at"]


class ProofOfDelivery(models.Model):
    """Proof-of-delivery capture with recipient confirmation and signature/photo metadata."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="proofs_of_delivery",
    )
    delivery = models.OneToOneField(
        Delivery,
        on_delete=models.CASCADE,
        related_name="proof_of_delivery",
    )
    recipient_name = models.CharField(max_length=200)
    signature_code = models.CharField(max_length=128, blank=True, default="")
    photo_evidence = models.FileField(upload_to="pod_photos/", null=True, blank=True)
    delivered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="captured_pods",
    )
    captured_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-captured_at"]
