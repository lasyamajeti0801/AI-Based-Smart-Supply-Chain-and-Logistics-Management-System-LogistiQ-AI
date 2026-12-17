"""Product and Category ViewSets with tenant isolation, RBAC, and SKU/barcode tools."""

from accounts.permissions import HasRolePermission
from django.http import HttpResponse
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from products.barcodes import generate_ean13_barcode, generate_sku, render_barcode_svg
from products.import_export import (
    export_products_csv,
    export_products_xlsx,
    import_products_from_file,
)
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

    @action(detail=False, methods=["get"], url_path="export")
    def export_catalog(self, request: Request) -> HttpResponse:
        file_format = request.query_params.get("file_format", "csv").lower()
        qs = self.filter_queryset(self.get_queryset())
        if file_format == "xlsx":
            payload = export_products_xlsx(qs)
            resp = HttpResponse(
                payload,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = 'attachment; filename="products.xlsx"'
            return resp
        payload = export_products_csv(qs)
        resp = HttpResponse(payload, content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="products.csv"'
        return resp

    @action(
        detail=False,
        methods=["post"],
        url_path="import",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def import_catalog(self, request: Request) -> Response:
        uploaded = request.FILES.get("file")
        if uploaded is None:
            return Response({"detail": "file field is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            result = import_products_from_file(
                uploaded.name,
                uploaded.read(),
                request.user.organization,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        code = status.HTTP_400_BAD_REQUEST if result["errors"] else status.HTTP_200_OK
        return Response(result, status=code)
