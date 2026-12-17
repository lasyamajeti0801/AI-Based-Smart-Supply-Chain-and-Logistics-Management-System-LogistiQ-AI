"""Serializers for Customer and SalesOrder APIs."""

from __future__ import annotations

from django.db import transaction
from rest_framework import serializers

from orders.models import Customer, OrderReturn, RefundRecord, SalesOrder, SalesOrderItem


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = (
            "id",
            "organization",
            "user",
            "name",
            "code",
            "email",
            "phone",
            "shipping_address",
            "city",
            "country",
            "latitude",
            "longitude",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")

    def validate_code(self, value: str) -> str:
        return value.strip().upper()


class SalesOrderItemSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)

    class Meta:
        model = SalesOrderItem
        fields = (
            "id",
            "product",
            "sku",
            "product_name",
            "quantity",
            "unit_price",
            "line_total",
            "reserved_quantity",
        )
        read_only_fields = ("id", "line_total", "reserved_quantity")


class SalesOrderSerializer(serializers.ModelSerializer):
    items = SalesOrderItemSerializer(many=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = SalesOrder
        fields = (
            "id",
            "organization",
            "order_number",
            "customer",
            "customer_name",
            "warehouse",
            "warehouse_code",
            "status",
            "total_amount",
            "notes",
            "created_by",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "organization",
            "status",
            "total_amount",
            "created_by",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs: dict) -> dict:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        customer = attrs.get("customer")
        warehouse = attrs.get("warehouse")
        items = attrs.get("items")

        if customer and org and customer.organization_id != org.id:
            raise serializers.ValidationError({"customer": "Customer belongs to another organization."})
        if warehouse and org and warehouse.organization_id != org.id:
            raise serializers.ValidationError({"warehouse": "Warehouse belongs to another organization."})
        if items is not None:
            if len(items) == 0:
                raise serializers.ValidationError({"items": "Order must contain at least one item."})
            for item in items:
                if org and item["product"].organization_id != org.id:
                    raise serializers.ValidationError(
                        {"items": "All products must belong to your organization."}
                    )
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict) -> SalesOrder:
        items_data = validated_data.pop("items")
        order = SalesOrder.objects.create(**validated_data)
        for item_data in items_data:
            unit_price = item_data.get("unit_price")
            if unit_price is None:
                unit_price = item_data["product"].selling_price
            SalesOrderItem.objects.create(
                sales_order=order,
                product=item_data["product"],
                quantity=item_data["quantity"],
                unit_price=unit_price,
            )
        order.recalculate_total()
        return order


class OrderReturnRequestSerializer(serializers.Serializer):
    rma_number = serializers.CharField(max_length=64)
    reason = serializers.CharField()
    restock_items = serializers.BooleanField(default=True)
    refund_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)


class OrderReturnSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="sales_order.order_number", read_only=True)

    class Meta:
        model = OrderReturn
        fields = (
            "id",
            "organization",
            "sales_order",
            "order_number",
            "rma_number",
            "reason",
            "restock_items",
            "status",
            "created_at",
        )


class RefundRecordSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="sales_order.order_number", read_only=True)

    class Meta:
        model = RefundRecord
        fields = (
            "id",
            "organization",
            "sales_order",
            "order_number",
            "order_return",
            "amount",
            "status",
            "reference_code",
            "processed_at",
        )
