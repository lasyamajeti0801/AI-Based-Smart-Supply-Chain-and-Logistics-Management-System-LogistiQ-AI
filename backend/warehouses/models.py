"""Warehouse, storage location, bin allocation, and picking task models."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from organizations.models import Organization
from products.models import Product


class Warehouse(models.Model):
    """Physical warehouse facility belonging to an organization."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="warehouses",
    )
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=40)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, default="USA")
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    capacity = models.PositiveIntegerField(default=10000)
    occupied_units = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"],
                name="uniq_warehouse_org_code",
            ),
            models.CheckConstraint(
                condition=models.Q(occupied_units__lte=models.F("capacity")),
                name="chk_warehouse_occupied_lte_capacity",
            ),
        ]

    @property
    def utilization_pct(self) -> float:
        if self.capacity == 0:
            return 0.0
        return round((self.occupied_units / self.capacity) * 100, 2)

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class StorageLocation(models.Model):
    """Aisle, rack, shelf, and bin coordinates within a warehouse."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="storage_locations",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="locations",
    )
    zone = models.CharField(max_length=32, default="A")
    aisle = models.CharField(max_length=16, default="01")
    rack = models.CharField(max_length=16, default="01")
    shelf = models.CharField(max_length=16, default="01")
    bin_code = models.CharField(max_length=64)
    max_capacity = models.PositiveIntegerField(default=500)
    current_load = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["warehouse", "bin_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["warehouse", "bin_code"],
                name="uniq_location_warehouse_bin",
            ),
            models.CheckConstraint(
                condition=models.Q(current_load__lte=models.F("max_capacity")),
                name="chk_location_load_lte_capacity",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.warehouse.code}:{self.bin_code}"


class BinAllocation(models.Model):
    """Assignment of a product SKU quantity into a specific storage bin."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="bin_allocations",
    )
    location = models.ForeignKey(
        StorageLocation,
        on_delete=models.CASCADE,
        related_name="allocations",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="bin_allocations",
    )
    quantity = models.PositiveIntegerField(default=0)
    allocated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["location", "product"],
                name="uniq_bin_allocation_location_product",
            ),
        ]


class PickingStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PICKING = "PICKING", "Picking"
    PACKED = "PACKED", "Packed"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class PickingTask(models.Model):
    """Warehouse picking and packing workflow task."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="picking_tasks",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="picking_tasks",
    )
    order_reference = models.CharField(max_length=64, db_index=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="picking_tasks",
    )
    status = models.CharField(
        max_length=20,
        choices=PickingStatus.choices,
        default=PickingStatus.PENDING,
        db_index=True,
    )
    items = models.JSONField(default=list)
    packing_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
