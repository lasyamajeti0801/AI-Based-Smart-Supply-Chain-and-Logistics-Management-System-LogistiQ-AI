"""Inventory balance and immutable stock movement ledger models."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from organizations.models import Organization
from products.models import Product


class InventoryItem(models.Model):
    """Per-organization, per-warehouse stock level for a product SKU."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="inventory_items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="inventory_items",
    )
    warehouse_code = models.CharField(max_length=40, default="MAIN", db_index=True)
    quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=20)
    max_stock_level = models.PositiveIntegerField(default=1000)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["product__sku", "warehouse_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "product", "warehouse_code"],
                name="uniq_inventory_org_product_wh",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0),
                name="chk_inventory_non_negative_qty",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved_quantity__lte=models.F("quantity")),
                name="chk_reserved_lte_quantity",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "warehouse_code"]),
        ]

    @property
    def available_quantity(self) -> int:
        return max(self.quantity - self.reserved_quantity, 0)

    @property
    def is_low_stock(self) -> bool:
        return self.available_quantity <= self.reorder_level

    def __str__(self) -> str:
        return f"{self.product.sku} @ {self.warehouse_code}: {self.quantity}"


class MovementType(models.TextChoices):
    STOCK_IN = "STOCK_IN", "Stock In"
    STOCK_OUT = "STOCK_OUT", "Stock Out"
    TRANSFER_IN = "TRANSFER_IN", "Transfer In"
    TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"
    ADJUSTMENT = "ADJUSTMENT", "Adjustment"
    RESERVATION = "RESERVATION", "Reservation"
    RELEASE = "RELEASE", "Release"


class StockMovement(models.Model):
    """Append-only audit trail of inventory balance changes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="stock_movements",
    )
    inventory_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.CASCADE,
        related_name="movements",
    )
    movement_type = models.CharField(
        max_length=24,
        choices=MovementType.choices,
        db_index=True,
    )
    quantity_delta = models.IntegerField()
    previous_quantity = models.PositiveIntegerField()
    new_quantity = models.PositiveIntegerField()
    reference_code = models.CharField(max_length=64, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.movement_type} ({self.quantity_delta:+d}) on {self.inventory_item}"


class AlertSeverity(models.TextChoices):
    LOW = "LOW", "Low Stock"
    CRITICAL = "CRITICAL", "Critical"
    OUT_OF_STOCK = "OUT_OF_STOCK", "Out of Stock"


class LowStockAlert(models.Model):
    """Alert generated when an inventory item breaches its reorder threshold."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="low_stock_alerts",
    )
    inventory_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.CASCADE,
        related_name="alerts",
    )
    current_available = models.PositiveIntegerField()
    reorder_level = models.PositiveIntegerField()
    recommended_order_qty = models.PositiveIntegerField(default=0)
    severity = models.CharField(
        max_length=20,
        choices=AlertSeverity.choices,
        default=AlertSeverity.LOW,
    )
    is_resolved = models.BooleanField(default=False, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.severity}: {self.inventory_item} ({self.current_available}/{self.reorder_level})"
