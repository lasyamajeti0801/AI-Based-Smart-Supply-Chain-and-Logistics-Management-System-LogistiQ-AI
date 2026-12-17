"""Serializers for PurchaseOrder and nested PurchaseOrderItem payloads."""

from __future__ import annotations

from django.db import transaction
from rest_framework import serializers

from procurement.models import GoodsReceipt, PurchaseOrder, PurchaseOrderItem, SupplierInvoice


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = (
            "id",
            "product",
            "sku",
            "product_name",
            "quantity_ordered",
            "quantity_received",
            "unit_cost",
            "line_total",
        )
        read_only_fields = ("id", "quantity_received", "line_total")


class PurchaseOrderSerializer(serializers.ModelSerializer):
    items = PurchaseOrderItemSerializer(many=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "organization",
            "po_number",
            "supplier",
            "supplier_name",
            "warehouse",
            "warehouse_code",
            "status",
            "expected_delivery_date",
            "total_amount",
            "notes",
            "rejection_reason",
            "created_by",
            "approved_by",
            "approved_at",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "organization",
            "status",
            "total_amount",
            "rejection_reason",
            "created_by",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs: dict) -> dict:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        supplier = attrs.get("supplier")
        warehouse = attrs.get("warehouse")
        items = attrs.get("items")

        if supplier and org and supplier.organization_id != org.id:
            raise serializers.ValidationError({"supplier": "Supplier belongs to another organization."})
        if warehouse and org and warehouse.organization_id != org.id:
            raise serializers.ValidationError({"warehouse": "Warehouse belongs to another organization."})
        if items is not None:
            if len(items) == 0:
                raise serializers.ValidationError({"items": "Purchase order must have at least one line item."})
            for item in items:
                if org and item["product"].organization_id != org.id:
                    raise serializers.ValidationError(
                        {"items": "All products must belong to your organization."}
                    )
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict) -> PurchaseOrder:
        items_data = validated_data.pop("items")
        po = PurchaseOrder.objects.create(**validated_data)
        for item_data in items_data:
            PurchaseOrderItem.objects.create(purchase_order=po, **item_data)
        po.recalculate_total()
        return po


class GoodsReceiptLineInputSerializer(serializers.Serializer):
    item_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)


class GoodsReceiptCreateSerializer(serializers.Serializer):
    receipt_number = serializers.CharField(max_length=64)
    lines = GoodsReceiptLineInputSerializer(many=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class GoodsReceiptSerializer(serializers.ModelSerializer):
    po_number = serializers.CharField(source="purchase_order.po_number", read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = (
            "id",
            "organization",
            "purchase_order",
            "po_number",
            "receipt_number",
            "received_by",
            "received_lines",
            "notes",
            "received_at",
        )
        read_only_fields = ("id", "organization", "received_by", "received_at")


class SupplierInvoiceSerializer(serializers.ModelSerializer):
    po_number = serializers.CharField(source="purchase_order.po_number", read_only=True)

    class Meta:
        model = SupplierInvoice
        fields = (
            "id",
            "organization",
            "purchase_order",
            "po_number",
            "invoice_number",
            "invoice_amount",
            "matched_amount",
            "variance_amount",
            "match_status",
            "issued_date",
            "created_at",
        )
        read_only_fields = (
            "id",
            "organization",
            "matched_amount",
            "variance_amount",
            "match_status",
            "created_at",
        )

    def validate_purchase_order(self, value: PurchaseOrder) -> PurchaseOrder:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if org and value.organization_id != org.id:
            raise serializers.ValidationError("Purchase order belongs to another organization.")
        return value
