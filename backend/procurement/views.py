"""Purchase Order CRUD ViewSet."""

from accounts.permissions import HasRolePermission
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, viewsets

from procurement.models import PurchaseOrder
from procurement.serializers import PurchaseOrderSerializer


class PurchaseOrderViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage purchase orders scoped to the authenticated user's organization."""

    queryset = (
        PurchaseOrder.objects.select_related("supplier", "warehouse", "created_by", "approved_by")
        .prefetch_related("items__product")
        .all()
    )
    serializer_class = PurchaseOrderSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "supplier", "warehouse"]
    search_fields = ["po_number", "supplier__name"]
    ordering_fields = ["created_at", "total_amount", "expected_delivery_date"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "procurement:read"
        return "procurement:write"

    def perform_create(self, serializer) -> None:
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )
