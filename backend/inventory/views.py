"""Inventory API ViewSets for stock mutations, alerts, thresholds, and ledger."""

from accounts.permissions import HasRolePermission
from django.db.models import F
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from inventory.models import InventoryItem, LowStockAlert, StockMovement
from inventory.serializers import (
    InventoryItemSerializer,
    LowStockAlertSerializer,
    ReorderThresholdSerializer,
    StockAdjustmentSerializer,
    StockMovementSerializer,
    StockOperationSerializer,
    StockTransferSerializer,
)
from inventory.services import (
    InsufficientStockError,
    adjust_stock,
    evaluate_low_stock_alert,
    record_stock_in,
    record_stock_out,
    transfer_stock,
)


class InventoryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage stock balances, mutations, transfers, adjustments, and thresholds."""

    queryset = InventoryItem.objects.select_related("product").all()
    serializer_class = InventoryItemSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["warehouse_code", "product"]
    search_fields = ["product__sku", "product__name", "warehouse_code"]
    ordering_fields = ["quantity", "reorder_level", "updated_at"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "inventory:read"
        return "inventory:write"

    @action(detail=False, methods=["post"], url_path="stock-in")
    @extend_schema(request=StockOperationSerializer, responses={200: InventoryItemSerializer})
    def stock_in(self, request: Request) -> Response:
        serializer = StockOperationSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        item, movement = record_stock_in(
            organization=request.user.organization,
            product=serializer.context["product_obj"],
            warehouse_code=serializer.validated_data["warehouse_code"],
            quantity=serializer.validated_data["quantity"],
            performed_by=request.user,
            reference_code=serializer.validated_data["reference_code"],
            notes=serializer.validated_data["notes"],
        )
        return Response(
            {
                "inventory_item": InventoryItemSerializer(item).data,
                "movement": StockMovementSerializer(movement).data,
            }
        )

    @action(detail=False, methods=["post"], url_path="stock-out")
    @extend_schema(request=StockOperationSerializer, responses={200: InventoryItemSerializer})
    def stock_out(self, request: Request) -> Response:
        serializer = StockOperationSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            item, movement = record_stock_out(
                organization=request.user.organization,
                product=serializer.context["product_obj"],
                warehouse_code=serializer.validated_data["warehouse_code"],
                quantity=serializer.validated_data["quantity"],
                performed_by=request.user,
                reference_code=serializer.validated_data["reference_code"],
                notes=serializer.validated_data["notes"],
            )
        except InsufficientStockError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "inventory_item": InventoryItemSerializer(item).data,
                "movement": StockMovementSerializer(movement).data,
            }
        )

    @action(detail=False, methods=["post"], url_path="transfer")
    @extend_schema(request=StockTransferSerializer, responses={200: dict})
    def transfer(self, request: Request) -> Response:
        serializer = StockTransferSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            src_item, dst_item = transfer_stock(
                organization=request.user.organization,
                product=serializer.context["product_obj"],
                source_warehouse=serializer.validated_data["source_warehouse"],
                target_warehouse=serializer.validated_data["target_warehouse"],
                quantity=serializer.validated_data["quantity"],
                performed_by=request.user,
                reference_code=serializer.validated_data["reference_code"],
                notes=serializer.validated_data["notes"],
            )
        except (InsufficientStockError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "source": InventoryItemSerializer(src_item).data,
                "target": InventoryItemSerializer(dst_item).data,
            }
        )

    @action(detail=False, methods=["post"], url_path="adjust")
    @extend_schema(request=StockAdjustmentSerializer, responses={200: dict})
    def adjust(self, request: Request) -> Response:
        serializer = StockAdjustmentSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            item, movement = adjust_stock(
                organization=request.user.organization,
                product=serializer.context["product_obj"],
                warehouse_code=serializer.validated_data["warehouse_code"],
                new_quantity=serializer.validated_data["new_quantity"],
                performed_by=request.user,
                reference_code=serializer.validated_data["reference_code"],
                notes=serializer.validated_data["notes"],
            )
        except (InsufficientStockError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "inventory_item": InventoryItemSerializer(item).data,
                "movement": StockMovementSerializer(movement).data,
            }
        )

    @action(detail=False, methods=["get"], url_path="low-stock")
    def low_stock(self, request: Request) -> Response:
        qs = self.get_queryset().filter(
            quantity__lte=F("reorder_level") + F("reserved_quantity")
        )
        return Response(InventoryItemSerializer(qs, many=True).data)

    @action(detail=True, methods=["patch"], url_path="threshold")
    def update_threshold(self, request: Request, pk=None) -> Response:
        item = self.get_object()
        serializer = ReorderThresholdSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item.reorder_level = serializer.validated_data["reorder_level"]
        if "max_stock_level" in serializer.validated_data:
            item.max_stock_level = serializer.validated_data["max_stock_level"]
        item.save(update_fields=["reorder_level", "max_stock_level", "updated_at"])
        evaluate_low_stock_alert(item)
        return Response(InventoryItemSerializer(item).data)


class LowStockAlertViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """View and resolve active low-stock replenishment alerts."""

    queryset = LowStockAlert.objects.select_related("inventory_item__product").all()
    serializer_class = LowStockAlertSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["severity", "is_resolved"]

    @property
    def required_capability(self) -> str:
        if self.action == "resolve":
            return "inventory:write"
        return "inventory:read"

    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request: Request, pk=None) -> Response:
        alert = self.get_object()
        alert.is_resolved = True
        alert.resolved_at = timezone.now()
        alert.save(update_fields=["is_resolved", "resolved_at"])
        return Response(LowStockAlertSerializer(alert).data)


class StockMovementViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Read-only ledger of all stock movements for auditability."""

    queryset = StockMovement.objects.select_related("inventory_item__product").all()
    serializer_class = StockMovementSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["movement_type", "inventory_item"]
    search_fields = ["reference_code", "inventory_item__product__sku", "notes"]

    @property
    def required_capability(self) -> str:
        return "inventory:read"
