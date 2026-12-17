"""Supplier registration and CRUD ViewSets."""

from accounts.permissions import HasRolePermission
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from suppliers.models import Supplier, SupplierStatus
from suppliers.serializers import SupplierRegistrationSerializer, SupplierSerializer


class SupplierViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Multi-tenant CRUD and onboarding endpoints for suppliers."""

    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "country"]
    search_fields = ["name", "code", "contact_email", "contact_name"]
    ordering_fields = ["name", "reliability_score", "lead_time_days", "created_at"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "suppliers:read"
        return "suppliers:write"

    @action(detail=False, methods=["post"], url_path="register")
    @extend_schema(request=SupplierRegistrationSerializer, responses={201: SupplierSerializer})
    def register(self, request: Request) -> Response:
        serializer = SupplierRegistrationSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        supplier = serializer.save(organization=request.user.organization)
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request: Request, pk=None) -> Response:
        supplier = self.get_object()
        supplier.status = SupplierStatus.ACTIVE
        supplier.save(update_fields=["status", "updated_at"])
        return Response(SupplierSerializer(supplier).data)
