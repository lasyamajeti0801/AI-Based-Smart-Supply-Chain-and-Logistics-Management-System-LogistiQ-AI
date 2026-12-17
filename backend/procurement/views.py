"""Purchase Order, Goods Receipt, and Three-Way Invoice Matching ViewSets."""

import csv
import io

from accounts.permissions import HasRolePermission
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from procurement.models import (
    GoodsReceipt,
    PurchaseOrder,
    PurchaseOrderStatus,
    SupplierInvoice,
)
from procurement.serializers import (
    GoodsReceiptCreateSerializer,
    GoodsReceiptSerializer,
    PurchaseOrderSerializer,
    SupplierInvoiceSerializer,
)
from procurement.services import (
    ProcurementWorkflowError,
    perform_three_way_match,
    process_goods_receipt,
)


class PurchaseOrderViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage purchase orders, approvals, and goods receipt intake."""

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

    @action(detail=True, methods=["post"], url_path="receive")
    @extend_schema(request=GoodsReceiptCreateSerializer, responses={201: GoodsReceiptSerializer})
    def receive(self, request: Request, pk=None) -> Response:
        po = self.get_object()
        serializer = GoodsReceiptCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            receipt = process_goods_receipt(
                po=po,
                receipt_number=serializer.validated_data["receipt_number"],
                lines=serializer.validated_data["lines"],
                received_by=request.user,
                notes=serializer.validated_data["notes"],
            )
        except ProcurementWorkflowError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(GoodsReceiptSerializer(receipt).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="summary")
    def summary_report(self, request: Request) -> Response:
        qs = self.get_queryset()
        by_status = list(
            qs.values("status").annotate(count=Count("id"), spend=Sum("total_amount")).order_by("status")
        )
        top_suppliers = list(
            qs.values("supplier__id", "supplier__name")
            .annotate(po_count=Count("id"), total_spend=Sum("total_amount"))
            .order_by("-total_spend")[:10]
        )
        total_spend = qs.aggregate(total=Sum("total_amount"))["total"] or 0
        invoice_qs = SupplierInvoice.objects.filter(organization=request.user.organization)
        invoice_summary = list(
            invoice_qs.values("match_status").annotate(count=Count("id")).order_by("match_status")
        )
        return Response(
            {
                "total_orders": qs.count(),
                "total_spend": f"{total_spend:.2f}",
                "by_status": by_status,
                "top_suppliers": top_suppliers,
                "invoice_matching": invoice_summary,
            }
        )

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request: Request) -> HttpResponse:
        qs = self.filter_queryset(self.get_queryset())
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["po_number", "supplier", "status", "total_amount", "created_at"])
        for po in qs:
            writer.writerow(
                [po.po_number, po.supplier.name, po.status, f"{po.total_amount:.2f}", po.created_at.isoformat()]
            )
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="purchase_orders.csv"'
        return resp


class GoodsReceiptViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Read-only view of recorded goods receipt notes."""

    queryset = GoodsReceipt.objects.select_related("purchase_order").all()
    serializer_class = GoodsReceiptSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["purchase_order"]

    @property
    def required_capability(self) -> str:
        return "procurement:read"


class SupplierInvoiceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage supplier invoices and automatic 3-way matching."""

    queryset = SupplierInvoice.objects.select_related("purchase_order").all()
    serializer_class = SupplierInvoiceSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["purchase_order", "match_status"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "procurement:read"
        return "procurement:write"

    def perform_create(self, serializer) -> None:
        invoice = serializer.save(organization=self.request.user.organization)
        perform_three_way_match(invoice)
