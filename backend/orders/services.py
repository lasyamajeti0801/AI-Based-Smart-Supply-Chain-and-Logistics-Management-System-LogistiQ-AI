"""Transactional stock reservation and order fulfillment workflows."""

from __future__ import annotations

from django.db import transaction
from inventory.models import InventoryItem, MovementType, StockMovement
from inventory.services import evaluate_low_stock_alert

from orders.models import SalesOrder, SalesOrderStatus


class OrderFulfillmentError(ValueError):
    """Raised when stock reservation or fulfillment violates inventory/order rules."""


@transaction.atomic
def reserve_order_stock(order: SalesOrder, *, performed_by=None) -> SalesOrder:
    """Atomically reserve available inventory for every line item on a sales order."""
    locked_order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked_order.status not in {SalesOrderStatus.PENDING, SalesOrderStatus.CONFIRMED}:
        raise OrderFulfillmentError(
            f"Cannot reserve stock for order in status {locked_order.status}."
        )

    wh_code = locked_order.warehouse.code if locked_order.warehouse else "MAIN"
    lines = list(locked_order.items.select_related("product").all())
    if not lines:
        raise OrderFulfillmentError("Cannot reserve an empty order.")

    for line in lines:
        inv = (
            InventoryItem.objects.select_for_update()
            .filter(
                organization=locked_order.organization,
                product=line.product,
                warehouse_code=wh_code,
            )
            .first()
        )
        if inv is None or inv.available_quantity < line.quantity:
            avail = inv.available_quantity if inv else 0
            raise OrderFulfillmentError(
                f"Insufficient available stock for {line.product.sku} at {wh_code}: "
                f"needed {line.quantity}, available {avail}."
            )
        inv.reserved_quantity += line.quantity
        inv.save(update_fields=["reserved_quantity", "updated_at"])

        line.reserved_quantity = line.quantity
        line.save(update_fields=["reserved_quantity"])

        StockMovement.objects.create(
            organization=locked_order.organization,
            inventory_item=inv,
            movement_type=MovementType.RESERVATION,
            quantity_delta=0,
            previous_quantity=inv.quantity,
            new_quantity=inv.quantity,
            reference_code=locked_order.order_number,
            notes=f"Reserved {line.quantity} units for {locked_order.order_number}",
            performed_by=performed_by,
        )
        evaluate_low_stock_alert(inv)

    locked_order.status = SalesOrderStatus.RESERVED
    locked_order.save(update_fields=["status", "updated_at"])
    return locked_order


@transaction.atomic
def ship_reserved_order(order: SalesOrder, *, performed_by=None) -> SalesOrder:
    """Release reservation and deduct physical stock upon order shipment."""
    locked_order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked_order.status not in {SalesOrderStatus.RESERVED, SalesOrderStatus.PACKED}:
        raise OrderFulfillmentError(
            f"Order must be RESERVED or PACKED before shipping (current: {locked_order.status})."
        )

    wh_code = locked_order.warehouse.code if locked_order.warehouse else "MAIN"
    for line in locked_order.items.select_related("product").all():
        inv = (
            InventoryItem.objects.select_for_update()
            .filter(
                organization=locked_order.organization,
                product=line.product,
                warehouse_code=wh_code,
            )
            .first()
        )
        if inv is None or inv.quantity < line.quantity:
            raise OrderFulfillmentError(f"Insufficient physical stock for {line.product.sku}.")
        prev_qty = inv.quantity
        inv.reserved_quantity = max(inv.reserved_quantity - line.reserved_quantity, 0)
        inv.quantity = prev_qty - line.quantity
        inv.save(update_fields=["reserved_quantity", "quantity", "updated_at"])

        line.reserved_quantity = 0
        line.save(update_fields=["reserved_quantity"])

        StockMovement.objects.create(
            organization=locked_order.organization,
            inventory_item=inv,
            movement_type=MovementType.STOCK_OUT,
            quantity_delta=-line.quantity,
            previous_quantity=prev_qty,
            new_quantity=inv.quantity,
            reference_code=locked_order.order_number,
            notes=f"Shipped {locked_order.order_number}",
            performed_by=performed_by,
        )
        evaluate_low_stock_alert(inv)

    locked_order.status = SalesOrderStatus.SHIPPED
    locked_order.save(update_fields=["status", "updated_at"])
    return locked_order


@transaction.atomic
def mark_order_delivered(order: SalesOrder) -> SalesOrder:
    """Mark a shipped order as delivered."""
    locked_order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked_order.status != SalesOrderStatus.SHIPPED:
        raise OrderFulfillmentError(
            f"Order must be SHIPPED before marking delivered (current: {locked_order.status})."
        )
    locked_order.status = SalesOrderStatus.DELIVERED
    locked_order.save(update_fields=["status", "updated_at"])
    return locked_order
