"""Serializers for Product and Category catalog endpoints."""

from rest_framework import serializers

from products.models import Category, Product


class CategorySerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True)

    class Meta:
        model = Category
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "parent",
            "parent_name",
            "description",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")

    def validate_code(self, value: str) -> str:
        return value.strip().upper()

    def validate_parent(self, value: Category | None) -> Category | None:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        if value and org and value.organization_id != org.id:
            raise serializers.ValidationError("Parent category must belong to your organization.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    supplier_name = serializers.CharField(source="preferred_supplier.name", read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "organization",
            "category",
            "category_name",
            "preferred_supplier",
            "supplier_name",
            "sku",
            "barcode",
            "name",
            "description",
            "unit_of_measure",
            "unit_cost",
            "selling_price",
            "weight_kg",
            "reorder_level",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "organization", "created_at", "updated_at")
        extra_kwargs = {
            "barcode": {"required": False, "allow_blank": True, "default": ""},
        }

    def validate_sku(self, value: str) -> str:
        return value.strip().upper()

    def validate(self, attrs: dict) -> dict:
        request = self.context.get("request")
        org = getattr(getattr(request, "user", None), "organization", None)
        category = attrs.get("category")
        supplier = attrs.get("preferred_supplier")
        if category and org and category.organization_id != org.id:
            raise serializers.ValidationError({"category": "Category belongs to another organization."})
        if supplier and org and supplier.organization_id != org.id:
            raise serializers.ValidationError(
                {"preferred_supplier": "Supplier belongs to another organization."}
            )
        return attrs
