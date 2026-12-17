"""Transactional inventory mutation services with row-level locking."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from organizations.models import Organization
from products.models import Product

from inventory.models import (
    AlertSeverity,
    InventoryItem,
    LowStockAlert,
    MovementType,
    StockMovement,
)


def evaluate_low_stock_alert(item: InventoryItem) -> LowStockAlert | None:
    """Create, update, or auto-resolve a LowStockAlert based on available stock."""
    avail = item.available_quantity
    open_alert = LowStockAlert.objects.filter(inventory_item=item, is_resolved=False).first()
    if avail > item.reorder_level:
        if open_alert is not None:
            open_alert.is_resolved = True
            open_alert.resolved_at = timezone.now()
            open_alert.save(update_fields=["is_resolved", "resolved_at"])
        return None

    if avail == 0:
        severity = AlertSeverity.OUT_OF_STOCK
    elif avail <= max(1, item.reorder_level // 2):
        severity = AlertSeverity.CRITICAL
    else:
        severity = AlertSeverity.LOW

    recommended = max(item.max_stock_level - avail, item.reorder_level * 2 - avail, 1)
    if open_alert is not None:
        open_alert.current_available = avail
        open_alert.reorder_level = item.reorder_level
        open_alert.recommended_order_qty = recommended
        open_alert.severity = severity
        open_alert.save(
            update_fields=[
                "current_available",
                "reorder_level",
                "recommended_order_qty",
                "severity",
            ]
        )
        return open_alert

    return LowStockAlert.objects.create(
        organization=item.organization,
        inventory_item=item,
        current_available=avail,
        reorder_level=item.reorder_level,
        recommended_order_qty=recommended,
        severity=severity,
    )


class InsufficientStockError(ValueError):
    """Raised when stock-out or transfer exceeds available unreserved stock."""


@transaction.atomic
def record_stock_in(
    *,
    organization: Organization,
    product: Product,
    warehouse_code: str,
    quantity: int,
    performed_by=None,
    reference_code: str = "",
    notes: str = "",
) -> tuple[InventoryItem, StockMovement]:
    """Atomically increment stock balance and append a STOCK_IN ledger row."""
    if quantity <= 0:
        raise ValueError("Stock-in quantity must be positive.")
    wh = warehouse_code.strip().upper() or "MAIN"
    item, created = InventoryItem.objects.select_for_update().get_or_create(
        organization=organization,
        product=product,
        warehouse_code=wh,
        defaults={
            "quantity": 0,
            "reorder_level": product.reorder_level,
        },
    )
    prev_qty = item.quantity
    item.quantity = prev_qty + quantity
    item.save(update_fields=["quantity", "updated_at"])

    movement = StockMovement.objects.create(
        organization=organization,
        inventory_item=item,
        movement_type=MovementType.STOCK_IN,
        quantity_delta=quantity,
        previous_quantity=prev_qty,
        new_quantity=item.quantity,
        reference_code=reference_code,
        notes=notes,
        performed_by=performed_by,
    )
    evaluate_low_stock_alert(item)
    return item, movement


@transaction.atomic
def record_stock_out(
    *,
    organization: Organization,
    product: Product,
    warehouse_code: str,
    quantity: int,
    performed_by=None,
    reference_code: str = "",
    notes: str = "",
) -> tuple[InventoryItem, StockMovement]:
    """Atomically decrement stock balance if available unreserved stock permits."""
    if quantity <= 0:
        raise ValueError("Stock-out quantity must be positive.")
    wh = warehouse_code.strip().upper() or "MAIN"
    item = (
        InventoryItem.objects.select_for_update()
        .filter(organization=organization, product=product, warehouse_code=wh)
        .first()
    )
    if item is None or item.available_quantity < quantity:
        avail = item.available_quantity if item else 0
        raise InsufficientStockError(
            f"Insufficient available stock at {wh}: requested {quantity}, available {avail}."
        )
    prev_qty = item.quantity
    item.quantity = prev_qty - quantity
    item.save(update_fields=["quantity", "updated_at"])

    movement = StockMovement.objects.create(
        organization=organization,
        inventory_item=item,
        movement_type=MovementType.STOCK_OUT,
        quantity_delta=-quantity,
        previous_quantity=prev_qty,
        new_quantity=item.quantity,
        reference_code=reference_code,
        notes=notes,
        performed_by=performed_by,
    )
    evaluate_low_stock_alert(item)
    return item, movement


@transaction.atomic
def transfer_stock(
    *,
    organization: Organization,
    product: Product,
    source_warehouse: str,
    target_warehouse: str,
    quantity: int,
    performed_by=None,
    reference_code: str = "",
    notes: str = "",
) -> tuple[InventoryItem, InventoryItem]:
    """Atomically transfer stock between two warehouse codes."""
    if quantity <= 0:
        raise ValueError("Transfer quantity must be positive.")
    src_wh = source_warehouse.strip().upper()
    dst_wh = target_warehouse.strip().upper()
    if not src_wh or not dst_wh or src_wh == dst_wh:
        raise ValueError("Source and destination warehouses must be distinct.")

    src_item = (
        InventoryItem.objects.select_for_update()
        .filter(organization=organization, product=product, warehouse_code=src_wh)
        .first()
    )
    if src_item is None or src_item.available_quantity < quantity:
        avail = src_item.available_quantity if src_item else 0
        raise InsufficientStockError(
            f"Insufficient available stock at {src_wh}: requested {quantity}, available {avail}."
        )

    dst_item, _ = InventoryItem.objects.select_for_update().get_or_create(
        organization=organization,
        product=product,
        warehouse_code=dst_wh,
        defaults={"quantity": 0, "reorder_level": product.reorder_level},
    )

    src_prev = src_item.quantity
    src_item.quantity = src_prev - quantity
    src_item.save(update_fields=["quantity", "updated_at"])

    dst_prev = dst_item.quantity
    dst_item.quantity = dst_prev + quantity
    dst_item.save(update_fields=["quantity", "updated_at"])

    StockMovement.objects.create(
        organization=organization,
        inventory_item=src_item,
        movement_type=MovementType.TRANSFER_OUT,
        quantity_delta=-quantity,
        previous_quantity=src_prev,
        new_quantity=src_item.quantity,
        reference_code=reference_code,
        notes=f"To {dst_wh}: {notes}".strip(),
        performed_by=performed_by,
    )
    StockMovement.objects.create(
        organization=organization,
        inventory_item=dst_item,
        movement_type=MovementType.TRANSFER_IN,
        quantity_delta=quantity,
        previous_quantity=dst_prev,
        new_quantity=dst_item.quantity,
        reference_code=reference_code,
        notes=f"From {src_wh}: {notes}".strip(),
        performed_by=performed_by,
    )
    evaluate_low_stock_alert(src_item)
    evaluate_low_stock_alert(dst_item)
    return src_item, dst_item


@transaction.atomic
def adjust_stock(
    *,
    organization: Organization,
    product: Product,
    warehouse_code: str,
    new_quantity: int,
    performed_by=None,
    reference_code: str = "",
    notes: str = "",
) -> tuple[InventoryItem, StockMovement]:
    """Perform a cycle-count adjustment ensuring balance covers reserved units."""
    if new_quantity < 0:
        raise ValueError("Adjusted quantity cannot be negative.")
    wh = warehouse_code.strip().upper() or "MAIN"
    item, _ = InventoryItem.objects.select_for_update().get_or_create(
        organization=organization,
        product=product,
        warehouse_code=wh,
        defaults={"quantity": 0, "reorder_level": product.reorder_level},
    )
    if new_quantity < item.reserved_quantity:
        raise InsufficientStockError(
            f"Adjusted quantity ({new_quantity}) cannot be less than reserved ({item.reserved_quantity})."
        )
    prev_qty = item.quantity
    delta = new_quantity - prev_qty
    item.quantity = new_quantity
    item.save(update_fields=["quantity", "updated_at"])

    movement = StockMovement.objects.create(
        organization=organization,
        inventory_item=item,
        movement_type=MovementType.ADJUSTMENT,
        quantity_delta=delta,
        previous_quantity=prev_qty,
        new_quantity=new_quantity,
        reference_code=reference_code,
        notes=notes,
        performed_by=performed_by,
    )
    evaluate_low_stock_alert(item)
    return item, movement
