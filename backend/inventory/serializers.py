"""Serializers for Inventory items, stock operations, alerts, and ledger movements."""

from products.models import Product
from rest_framework import serializers

from inventory.models import InventoryItem, LowStockAlert, StockMovement


class InventoryItemSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit_cost = serializers.DecimalField(
        source="product.unit_cost", max_digits=12, decimal_places=2, read_only=True
    )
    available_quantity = serializers.IntegerField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = InventoryItem
        fields = (
            "id",
            "organization",
            "product",
            "sku",
            "product_name",
            "unit_cost",
            "warehouse_code",
            "quantity",
            "reserved_quantity",
            "available_quantity",
            "reorder_level",
            "max_stock_level",
            "is_low_stock",
            "updated_at",
        )
        read_only_fields = ("id", "organization", "updated_at")


class StockMovementSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="inventory_item.product.sku", read_only=True)
    warehouse_code = serializers.CharField(source="inventory_item.warehouse_code", read_only=True)

    class Meta:
        model = StockMovement
        fields = (
            "id",
            "inventory_item",
            "sku",
            "warehouse_code",
            "movement_type",
            "quantity_delta",
            "previous_quantity",
            "new_quantity",
            "reference_code",
            "notes",
            "performed_by",
            "created_at",
        )


def _validate_org_product(serializer: serializers.Serializer, value):
    request = serializer.context.get("request")
    org = getattr(getattr(request, "user", None), "organization", None)
    product = Product.objects.filter(id=value, organization=org).first()
    if product is None:
        raise serializers.ValidationError("Product not found in your organization.")
    serializer.context["product_obj"] = product
    return value


class StockOperationSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    warehouse_code = serializers.CharField(max_length=40, default="MAIN")
    quantity = serializers.IntegerField(min_value=1)
    reference_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_product_id(self, value):
        return _validate_org_product(self, value)


class StockTransferSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    source_warehouse = serializers.CharField(max_length=40)
    target_warehouse = serializers.CharField(max_length=40)
    quantity = serializers.IntegerField(min_value=1)
    reference_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_product_id(self, value):
        return _validate_org_product(self, value)


class StockAdjustmentSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    warehouse_code = serializers.CharField(max_length=40, default="MAIN")
    new_quantity = serializers.IntegerField(min_value=0)
    reference_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_product_id(self, value):
        return _validate_org_product(self, value)


class LowStockAlertSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="inventory_item.product.sku", read_only=True)
    product_name = serializers.CharField(source="inventory_item.product.name", read_only=True)
    warehouse_code = serializers.CharField(source="inventory_item.warehouse_code", read_only=True)

    class Meta:
        model = LowStockAlert
        fields = (
            "id",
            "inventory_item",
            "sku",
            "product_name",
            "warehouse_code",
            "current_available",
            "reorder_level",
            "recommended_order_qty",
            "severity",
            "is_resolved",
            "resolved_at",
            "created_at",
        )


class ReorderThresholdSerializer(serializers.Serializer):
    reorder_level = serializers.IntegerField(min_value=0)
    max_stock_level = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs: dict) -> dict:
        max_lvl = attrs.get("max_stock_level")
        if max_lvl is not None and max_lvl < attrs["reorder_level"]:
            raise serializers.ValidationError(
                {"max_stock_level": "max_stock_level must be >= reorder_level."}
            )
        return attrs
