"""Goods receipt and three-way supplier invoice matching services."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from inventory.services import record_stock_in

from procurement.models import (
    GoodsReceipt,
    InvoiceMatchStatus,
    PurchaseOrder,
    PurchaseOrderStatus,
    SupplierInvoice,
)


class ProcurementWorkflowError(ValueError):
    """Raised when goods receipt or invoice matching violates PO invariants."""


@transaction.atomic
def process_goods_receipt(
    *,
    po: PurchaseOrder,
    receipt_number: str,
    lines: list[dict],
    received_by=None,
    notes: str = "",
) -> GoodsReceipt:
    """Receive PO line quantities, update PO status, and stock-in to inventory."""
    po_locked = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if po_locked.status not in {
        PurchaseOrderStatus.APPROVED,
        PurchaseOrderStatus.PARTIALLY_RECEIVED,
    }:
        raise ProcurementWorkflowError(
            f"PO must be APPROVED or PARTIALLY_RECEIVED before receiving (current: {po_locked.status})."
        )
    if not lines:
        raise ProcurementWorkflowError("At least one received line is required.")

    wh_code = po_locked.warehouse.code if po_locked.warehouse else "MAIN"
    items_by_id = {str(item.id): item for item in po_locked.items.select_related("product")}

    recorded_lines: list[dict] = []
    for entry in lines:
        item_id = str(entry["item_id"])
        qty = int(entry["quantity"])
        if qty <= 0:
            raise ProcurementWorkflowError("Received quantity must be positive.")
        po_item = items_by_id.get(item_id)
        if po_item is None:
            raise ProcurementWorkflowError(f"Line item {item_id} does not belong to this PO.")
        remaining = po_item.quantity_ordered - po_item.quantity_received
        if qty > remaining:
            raise ProcurementWorkflowError(
                f"Cannot receive {qty} of {po_item.product.sku}; remaining ordered is {remaining}."
            )

        po_item.quantity_received += qty
        po_item.save(update_fields=["quantity_received"])

        record_stock_in(
            organization=po_locked.organization,
            product=po_item.product,
            warehouse_code=wh_code,
            quantity=qty,
            performed_by=received_by,
            reference_code=receipt_number,
            notes=f"GRN for {po_locked.po_number}",
        )
        recorded_lines.append({"item_id": item_id, "sku": po_item.product.sku, "quantity": qty})

    all_received = all(
        item.quantity_received >= item.quantity_ordered for item in po_locked.items.all()
    )
    po_locked.status = (
        PurchaseOrderStatus.RECEIVED if all_received else PurchaseOrderStatus.PARTIALLY_RECEIVED
    )
    po_locked.save(update_fields=["status", "updated_at"])

    return GoodsReceipt.objects.create(
        organization=po_locked.organization,
        purchase_order=po_locked,
        receipt_number=receipt_number,
        received_by=received_by,
        received_lines=recorded_lines,
        notes=notes,
    )


def perform_three_way_match(invoice: SupplierInvoice) -> SupplierInvoice:
    """Compare invoice amount against total received PO value (PO vs GRN vs Invoice)."""
    po = invoice.purchase_order
    received_value = sum(
        (Decimal(item.quantity_received) * item.unit_cost for item in po.items.all()),
        Decimal("0.00"),
    )
    variance = invoice.invoice_amount - received_value
    invoice.matched_amount = received_value
    invoice.variance_amount = variance
    invoice.match_status = (
        InvoiceMatchStatus.MATCHED
        if abs(variance) <= Decimal("0.01") and received_value > Decimal("0.00")
        else InvoiceMatchStatus.DISCREPANCY
    )
    invoice.save(update_fields=["matched_amount", "variance_amount", "match_status"])
    return invoice
