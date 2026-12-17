"""Purchase Order CRUD and multi-level approval workflow ViewSet."""

from accounts.permissions import HasRolePermission
from django.utils import timezone
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from procurement.models import PurchaseOrder, PurchaseOrderStatus
from procurement.serializers import PurchaseOrderSerializer


class PurchaseOrderViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage purchase orders and approval state transitions."""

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
        if self.action in {"approve", "reject"}:
            return "procurement:approve"
        if self.request.method in permissions.SAFE_METHODS:
            return "procurement:read"
        return "procurement:write"

    def perform_create(self, serializer) -> None:
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request: Request, pk=None) -> Response:
        po = self.get_object()
        if po.status != PurchaseOrderStatus.DRAFT:
            return Response(
                {"detail": f"Only DRAFT purchase orders can be submitted (current: {po.status})."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        po.status = PurchaseOrderStatus.PENDING_APPROVAL
        po.save(update_fields=["status", "updated_at"])
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request: Request, pk=None) -> Response:
        po = self.get_object()
        if po.status != PurchaseOrderStatus.PENDING_APPROVAL:
            return Response(
                {"detail": f"Only PENDING_APPROVAL orders can be approved (current: {po.status})."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        po.status = PurchaseOrderStatus.APPROVED
        po.approved_by = request.user
        po.approved_at = timezone.now()
        po.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request: Request, pk=None) -> Response:
        po = self.get_object()
        if po.status != PurchaseOrderStatus.PENDING_APPROVAL:
            return Response(
                {"detail": f"Only PENDING_APPROVAL orders can be rejected (current: {po.status})."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reason = str(request.data.get("reason", "")).strip()
        if not reason:
            return Response(
                {"detail": "Rejection reason is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        po.status = PurchaseOrderStatus.REJECTED
        po.rejection_reason = reason
        po.save(update_fields=["status", "rejection_reason", "updated_at"])
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request: Request, pk=None) -> Response:
        po = self.get_object()
        if po.status in {PurchaseOrderStatus.RECEIVED, PurchaseOrderStatus.CANCELLED}:
            return Response(
                {"detail": f"Cannot cancel order in status {po.status}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        po.status = PurchaseOrderStatus.CANCELLED
        po.save(update_fields=["status", "updated_at"])
        return Response(PurchaseOrderSerializer(po).data)
