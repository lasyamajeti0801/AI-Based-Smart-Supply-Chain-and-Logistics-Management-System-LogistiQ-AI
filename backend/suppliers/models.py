"""Supplier, contract, and performance scorecard models."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from organizations.models import Organization


class SupplierStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Onboarding"
    ACTIVE = "ACTIVE", "Active"
    ON_HOLD = "ON_HOLD", "On Hold"
    SUSPENDED = "SUSPENDED", "Suspended"


class Supplier(models.Model):
    """Multi-tenant supplier entity."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="suppliers",
    )
    name = models.CharField(max_length=200, db_index=True)
    code = models.CharField(max_length=40)
    contact_name = models.CharField(max_length=150, blank=True)
    contact_email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    country = models.CharField(max_length=80, default="USA")
    status = models.CharField(
        max_length=20,
        choices=SupplierStatus.choices,
        default=SupplierStatus.ACTIVE,
        db_index=True,
    )
    lead_time_days = models.PositiveIntegerField(default=7)
    reliability_score = models.FloatField(
        default=95.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
    )
    payment_terms = models.CharField(max_length=64, default="Net 30")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"],
                name="uniq_supplier_org_code",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class ContractStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    ACTIVE = "ACTIVE", "Active"
    EXPIRED = "EXPIRED", "Expired"
    TERMINATED = "TERMINATED", "Terminated"


class SupplierContract(models.Model):
    """Supplier agreement and attached compliance/contract document."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="supplier_contracts",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="contracts",
    )
    contract_number = models.CharField(max_length=64)
    title = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=ContractStatus.choices,
        default=ContractStatus.ACTIVE,
    )
    sla_on_time_target = models.FloatField(
        default=95.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
    )
    document = models.FileField(upload_to="supplier_contracts/", null=True, blank=True)
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_supplier_contracts",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "contract_number"],
                name="uniq_contract_org_number",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.contract_number} - {self.supplier.name}"


class SupplierScorecard(models.Model):
    """Periodic supplier performance evaluation record."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="supplier_scorecards",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="scorecards",
    )
    period_label = models.CharField(max_length=32)
    on_time_delivery_rate = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    quality_acceptance_rate = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    fulfillment_rate = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    responsiveness_score = models.FloatField(
        default=90.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
    )
    composite_score = models.FloatField(default=0.0)
    evaluated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-evaluated_at"]

    def save(self, *args, **kwargs) -> None:
        self.composite_score = round(
            0.35 * self.on_time_delivery_rate
            + 0.30 * self.quality_acceptance_rate
            + 0.25 * self.fulfillment_rate
            + 0.10 * self.responsiveness_score,
            2,
        )
        super().save(*args, **kwargs)
