"""Product and Category ViewSets with tenant isolation and RBAC."""

from accounts.permissions import HasRolePermission
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, viewsets

from products.models import Category, Product
from products.serializers import CategorySerializer, ProductSerializer


class CategoryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage hierarchical product categories per organization."""

    queryset = Category.objects.select_related("parent").all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    search_fields = ["name", "code"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "products:read"
        return "products:write"


class ProductViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage multi-tenant product catalog items."""

    queryset = Product.objects.select_related("category", "preferred_supplier").all()
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["category", "preferred_supplier", "is_active"]
    search_fields = ["sku", "barcode", "name", "description"]
    ordering_fields = ["name", "sku", "unit_cost", "selling_price", "created_at"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "products:read"
        return "products:write"
