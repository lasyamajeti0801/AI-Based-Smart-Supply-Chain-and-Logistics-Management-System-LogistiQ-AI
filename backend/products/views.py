"""Product and Category ViewSets with tenant isolation, RBAC, and SKU/barcode tools."""

from accounts.permissions import HasRolePermission
from django.http import HttpResponse
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from products.barcodes import generate_ean13_barcode, generate_sku, render_barcode_svg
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

    @action(detail=False, methods=["post"], url_path="generate-sku")
    def generate_sku_codes(self, request: Request) -> Response:
        cat_code = str(request.data.get("category_code", "GEN"))
        name = str(request.data.get("name", "ITEM"))
        sku = generate_sku(category_code=cat_code, name=name)
        while Product.objects.filter(organization=request.user.organization, sku=sku).exists():
            sku = generate_sku(category_code=cat_code, name=name)

        barcode = generate_ean13_barcode()
        while Product.objects.filter(
            organization=request.user.organization, barcode=barcode
        ).exists():
            barcode = generate_ean13_barcode()
        return Response({"sku": sku, "barcode": barcode})

    @action(detail=False, methods=["get"], url_path="lookup-barcode")
    def lookup_barcode(self, request: Request) -> Response:
        barcode = request.query_params.get("barcode", "").strip()
        if not barcode:
            return Response(
                {"detail": "barcode query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        product = self.get_queryset().filter(barcode=barcode).first()
        if not product:
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProductSerializer(product).data)

    @action(detail=True, methods=["get"], url_path="barcode-svg")
    def barcode_svg(self, request: Request, pk=None) -> HttpResponse:
        product = self.get_object()
        code = product.barcode or product.sku
        svg = render_barcode_svg(code=code, label=product.name)
        return HttpResponse(svg, content_type="image/svg+xml")
