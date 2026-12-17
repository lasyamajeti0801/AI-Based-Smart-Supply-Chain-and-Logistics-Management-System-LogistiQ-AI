"""Customer and SalesOrder API ViewSets with fulfillment & reservation actions."""

from accounts.models import UserRole
from accounts.permissions import HasRolePermission
from django.db.models import Q
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from orders.models import Customer, SalesOrder
from orders.serializers import CustomerSerializer, SalesOrderSerializer
from orders.services import (
    OrderFulfillmentError,
    mark_order_delivered,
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
    """Create, reserve, fulfill, and track customer sales orders."""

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
