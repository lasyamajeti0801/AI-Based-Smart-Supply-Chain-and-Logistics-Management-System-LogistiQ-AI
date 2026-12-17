"""Transactional stock reservation and order fulfillment workflows."""

from __future__ import annotations

from django.db import transaction
from inventory.models import InventoryItem, MovementType, StockMovement
from inventory.services import evaluate_low_stock_alert, record_stock_in

from orders.models import (
    OrderReturn,
    RefundRecord,
    RefundStatus,
    ReturnStatus,
    SalesOrder,
    SalesOrderStatus,
)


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


@transaction.atomic
def cancel_sales_order(
    order: SalesOrder,
    *,
    performed_by=None,
    refund_amount=None,
) -> SalesOrder:
    """Cancel an unshipped sales order, release reserved stock, and log optional refund."""
    locked_order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked_order.status in {
        SalesOrderStatus.SHIPPED,
        SalesOrderStatus.DELIVERED,
        SalesOrderStatus.CANCELLED,
        SalesOrderStatus.RETURNED,
    }:
        raise OrderFulfillmentError(f"Cannot cancel order in status {locked_order.status}.")

    wh_code = locked_order.warehouse.code if locked_order.warehouse else "MAIN"
    for line in locked_order.items.select_related("product").all():
        if line.reserved_quantity > 0:
            inv = (
                InventoryItem.objects.select_for_update()
                .filter(
                    organization=locked_order.organization,
                    product=line.product,
                    warehouse_code=wh_code,
                )
                .first()
            )
            if inv is not None:
                inv.reserved_quantity = max(inv.reserved_quantity - line.reserved_quantity, 0)
                inv.save(update_fields=["reserved_quantity", "updated_at"])
                StockMovement.objects.create(
                    organization=locked_order.organization,
                    inventory_item=inv,
                    movement_type=MovementType.RELEASE,
                    quantity_delta=0,
                    previous_quantity=inv.quantity,
                    new_quantity=inv.quantity,
                    reference_code=locked_order.order_number,
                    notes=f"Released reservation on cancel of {locked_order.order_number}",
                    performed_by=performed_by,
                )
                evaluate_low_stock_alert(inv)
            line.reserved_quantity = 0
            line.save(update_fields=["reserved_quantity"])

    locked_order.status = SalesOrderStatus.CANCELLED
    locked_order.save(update_fields=["status", "updated_at"])

    if refund_amount is not None:
        RefundRecord.objects.create(
            organization=locked_order.organization,
            sales_order=locked_order,
            amount=refund_amount,
            status=RefundStatus.PROCESSED,
            reference_code=f"REF-{locked_order.order_number}",
        )
    return locked_order


@transaction.atomic
def process_order_return(
    order: SalesOrder,
    *,
    rma_number: str,
    reason: str,
    restock_items: bool = True,
    refund_amount=None,
    performed_by=None,
) -> tuple[OrderReturn, RefundRecord]:
    """Create a return authorization for a delivered order, restock inventory, and record refund."""
    locked_order = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked_order.status != SalesOrderStatus.DELIVERED:
        raise OrderFulfillmentError(
            f"Only DELIVERED orders can be returned (current: {locked_order.status})."
        )

    wh_code = locked_order.warehouse.code if locked_order.warehouse else "MAIN"
    if restock_items:
        for line in locked_order.items.select_related("product").all():
            record_stock_in(
                organization=locked_order.organization,
                product=line.product,
                warehouse_code=wh_code,
                quantity=line.quantity,
                performed_by=performed_by,
                reference_code=rma_number,
                notes=f"Customer return {rma_number} for {locked_order.order_number}",
            )

    order_return = OrderReturn.objects.create(
        organization=locked_order.organization,
        sales_order=locked_order,
        rma_number=rma_number,
        reason=reason,
        restock_items=restock_items,
        status=ReturnStatus.RESTOCKED if restock_items else ReturnStatus.APPROVED,
    )
    locked_order.status = SalesOrderStatus.RETURNED
    locked_order.save(update_fields=["status", "updated_at"])

    amount = refund_amount if refund_amount is not None else locked_order.total_amount
    refund = RefundRecord.objects.create(
        organization=locked_order.organization,
        sales_order=locked_order,
        order_return=order_return,
        amount=amount,
        status=RefundStatus.PROCESSED,
        reference_code=f"REF-{rma_number}",
    )
    return order_return, refund
