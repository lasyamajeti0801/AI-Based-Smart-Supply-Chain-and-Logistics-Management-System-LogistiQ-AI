"""Shipment tracking and checkpoint event models."""

from __future__ import annotations

import uuid

from deliveries.models import Delivery
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from fleet.models import Vehicle
from organizations.models import Organization


class ShipmentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Dispatch"
    IN_TRANSIT = "IN_TRANSIT", "In Transit"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY", "Out for Delivery"
    DELAYED = "DELAYED", "Delayed"
    DELIVERED = "DELIVERED", "Delivered"
    CANCELLED = "CANCELLED", "Cancelled"


class Shipment(models.Model):
    """Multi-tenant shipment with live coordinates, carrier telemetry, and ETA."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="shipments",
    )
    tracking_number = models.CharField(max_length=64)
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shipments",
    )
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shipments",
    )
    carrier_name = models.CharField(max_length=120, default="LogistiQ Fleet")
    origin_name = models.CharField(max_length=150)
    origin_lat = models.FloatField(default=30.2672)
    origin_lng = models.FloatField(default=-97.7431)
    destination_name = models.CharField(max_length=150)
    destination_lat = models.FloatField(default=30.39)
    destination_lng = models.FloatField(default=-97.72)
    current_lat = models.FloatField(null=True, blank=True)
    current_lng = models.FloatField(null=True, blank=True)
    total_distance_km = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    remaining_distance_km = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    average_speed_kmh = models.FloatField(default=55.0, validators=[MinValueValidator(1.0)])
    status = models.CharField(
        max_length=24,
        choices=ShipmentStatus.choices,
        default=ShipmentStatus.PENDING,
        db_index=True,
    )
    dispatched_at = models.DateTimeField(null=True, blank=True)
    scheduled_eta = models.DateTimeField()
    predicted_eta = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "tracking_number"],
                name="uniq_shipment_org_tracking",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tracking_number} ({self.status})"


class ShipmentEvent(models.Model):
    """Chronological checkpoint event for a tracked shipment."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="shipment_events",
    )
    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="events",
    )
    event_type = models.CharField(max_length=40)
    location_name = models.CharField(max_length=150)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    status_after = models.CharField(max_length=24, choices=ShipmentStatus.choices)
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-occurred_at"]
