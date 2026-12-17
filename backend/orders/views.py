"""Customer, SalesOrder, Returns, and Refund ViewSets."""

from accounts.models import UserRole
from accounts.permissions import HasRolePermission
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from orders.models import Customer, OrderReturn, RefundRecord, SalesOrder
from orders.serializers import (
    CustomerSerializer,
    OrderReturnRequestSerializer,
    OrderReturnSerializer,
    RefundRecordSerializer,
    SalesOrderSerializer,
)
from orders.services import (
    OrderFulfillmentError,
    cancel_sales_order,
    mark_order_delivered,
    process_order_return,
    reserve_order_stock,
    ship_reserved_order,
)


class CustomerViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage organization customers and delivery addresses."""

    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["country", "is_active"]
    search_fields = ["name", "code", "email", "city"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "orders:read"
        return "orders:write"


class SalesOrderViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Create, reserve, fulfill, cancel, and return customer sales orders."""

    queryset = (
        SalesOrder.objects.select_related("customer", "warehouse", "created_by")
        .prefetch_related("items__product")
        .all()
    )
    serializer_class = SalesOrderSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "customer", "warehouse"]
    search_fields = ["order_number", "customer__name"]
    ordering_fields = ["created_at", "total_amount"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "orders:read"
        return "orders:write"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == UserRole.CUSTOMER:
            return qs.filter(Q(created_by=user) | Q(customer__user=user))
        return qs

    def perform_create(self, serializer) -> None:
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"], url_path="reserve")
    def reserve(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        try:
            updated = reserve_order_stock(order, performed_by=request.user)
        except OrderFulfillmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SalesOrderSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="ship")
    def ship(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        try:
            updated = ship_reserved_order(order, performed_by=request.user)
        except OrderFulfillmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SalesOrderSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="deliver")
    def deliver(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        try:
            updated = mark_order_delivered(order)
        except OrderFulfillmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SalesOrderSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        refund_amount = request.data.get("refund_amount")
        try:
            updated = cancel_sales_order(
                order,
                performed_by=request.user,
                refund_amount=refund_amount,
            )
        except OrderFulfillmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SalesOrderSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="return")
    @extend_schema(request=OrderReturnRequestSerializer, responses={201: dict})
    def return_order(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        serializer = OrderReturnRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order_return, refund = process_order_return(
                order,
                rma_number=serializer.validated_data["rma_number"],
                reason=serializer.validated_data["reason"],
                restock_items=serializer.validated_data["restock_items"],
                refund_amount=serializer.validated_data.get("refund_amount"),
                performed_by=request.user,
            )
        except OrderFulfillmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "return": OrderReturnSerializer(order_return).data,
                "refund": RefundRecordSerializer(refund).data,
            },
            status=status.HTTP_201_CREATED,
        )


class OrderReturnViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """View customer return authorizations."""

    queryset = OrderReturn.objects.select_related("sales_order").all()
    serializer_class = OrderReturnSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "sales_order"]

    @property
    def required_capability(self) -> str:
        return "orders:read"


class RefundRecordViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """View processed refund records."""

    queryset = RefundRecord.objects.select_related("sales_order", "order_return").all()
    serializer_class = RefundRecordSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "sales_order"]

    @property
    def required_capability(self) -> str:
        return "orders:read"
