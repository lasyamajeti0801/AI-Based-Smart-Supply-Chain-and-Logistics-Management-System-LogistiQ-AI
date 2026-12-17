"""Vehicle, driver, maintenance scheduling, and fuel log models."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from organizations.models import Organization


class VehicleStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", "Available"
    IN_USE = "IN_USE", "In Use"
    MAINTENANCE = "MAINTENANCE", "In Maintenance"
    RETIRED = "RETIRED", "Retired"


class Vehicle(models.Model):
    """Fleet vehicle tracked for capacity, mileage, maintenance, and telemetry."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="vehicles",
    )
    registration_number = models.CharField(max_length=40)
    make_model = models.CharField(max_length=120)
    vehicle_type = models.CharField(max_length=40, default="VAN")
    capacity_kg = models.FloatField(default=1500.0, validators=[MinValueValidator(0.0)])
    odometer_km = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    vehicle_age_years = models.FloatField(default=1.0, validators=[MinValueValidator(0.0)])
    avg_engine_temp_c = models.FloatField(default=88.0)
    vibration_index = models.FloatField(default=0.2)
    status = models.CharField(
        max_length=20,
        choices=VehicleStatus.choices,
        default=VehicleStatus.AVAILABLE,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["registration_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "registration_number"],
                name="uniq_vehicle_org_reg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.registration_number} ({self.make_model})"


class Driver(models.Model):
    """Fleet driver linked optionally to an authenticated delivery user account."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="drivers",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="driver_profiles",
    )
    full_name = models.CharField(max_length=150)
    license_number = models.CharField(max_length=64)
    phone = models.CharField(max_length=40, blank=True, default="")
    assigned_vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="drivers",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "license_number"],
                name="uniq_driver_org_license",
            ),
        ]


class MaintenanceStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"


class MaintenanceRecord(models.Model):
    """Preventive, breakdown, or inspection maintenance log for a fleet vehicle."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="maintenance_records",
    )
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name="maintenance_records",
    )
    maintenance_type = models.CharField(max_length=40, default="PREVENTIVE")
    scheduled_date = models.DateField()
    completed_date = models.DateField(null=True, blank=True)
    cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    odometer_at_service_km = models.FloatField(default=0.0)
    is_breakdown = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        choices=MaintenanceStatus.choices,
        default=MaintenanceStatus.SCHEDULED,
    )
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scheduled_date"]


class FuelLog(models.Model):
    """Fuel refill and operational cost log per vehicle."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="fuel_logs",
    )
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name="fuel_logs",
    )
    logged_date = models.DateField()
    liters = models.FloatField(validators=[MinValueValidator(0.1)])
    total_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    odometer_km = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    distance_since_last_km = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-logged_date"]
