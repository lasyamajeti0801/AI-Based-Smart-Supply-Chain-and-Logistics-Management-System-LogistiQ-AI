"""Serializers for warehouses, storage locations, and capacity management."""

from products.models import Product
from rest_framework import serializers

from warehouses.models import BinAllocation, PickingTask, StorageLocation, Warehouse


class WarehouseSerializer(serializers.ModelSerializer):
    utilization_pct = serializers.FloatField(read_only=True)
    available_capacity = serializers.SerializerMethodField()

    class Meta:
        model = Warehouse
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "address",
            "city",
            "country",
            "latitude",
            "longitude",
            "capacity",
            "occupied_units",
            "available_capacity",
            "utilization_pct",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "organization", "occupied_units", "created_at")

    def get_available_capacity(self, obj: Warehouse) -> int:
        return max(obj.capacity - obj.occupied_units, 0)

    def validate_code(self, value: str) -> str:
        return value.strip().upper()


class WarehouseCapacitySerializer(serializers.Serializer):
    capacity = serializers.IntegerField(min_value=1, required=False)
    occupied_units = serializers.IntegerField(min_value=0, required=False)


class StorageLocationSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StorageLocation
        fields = (
            "id",
            "organization",
            "warehouse",
            "warehouse_code",
            "zone",
            "aisle",
            "rack",
            "shelf",
            "bin_code",
            "max_capacity",
            "current_load",
            "is_active",
        )
        read_only_fields = ("id", "organization", "current_load")

    def validate_warehouse(self, value: Warehouse) -> Warehouse:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if org and value.organization_id != org.id:
            raise serializers.ValidationError("Warehouse belongs to another organization.")
        return value


class BinAllocationSerializer(serializers.ModelSerializer):
    bin_code = serializers.CharField(source="location.bin_code", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = BinAllocation
        fields = ("id", "organization", "location", "bin_code", "product", "sku", "quantity", "allocated_at")
        read_only_fields = ("id", "organization", "allocated_at")


class BinAllocationActionSerializer(serializers.Serializer):
    location_id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)

    def validate(self, attrs: dict) -> dict:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        loc = StorageLocation.objects.filter(id=attrs["location_id"], organization=org).first()
        prod = Product.objects.filter(id=attrs["product_id"], organization=org).first()
        if loc is None:
            raise serializers.ValidationError({"location_id": "Storage location not found."})
        if prod is None:
            raise serializers.ValidationError({"product_id": "Product not found."})
        attrs["location_obj"] = loc
        attrs["product_obj"] = prod
        return attrs


class PickingTaskSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = PickingTask
        fields = (
            "id",
            "organization",
            "warehouse",
            "warehouse_code",
            "order_reference",
            "assigned_to",
            "status",
            "items",
            "packing_notes",
            "created_at",
            "completed_at",
        )
        read_only_fields = ("id", "organization", "status", "created_at", "completed_at")

    def validate_warehouse(self, value: Warehouse) -> Warehouse:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if org and value.organization_id != org.id:
            raise serializers.ValidationError("Warehouse belongs to another organization.")
        return value
