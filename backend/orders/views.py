"""Customer and SalesOrder API ViewSets with RBAC and tenant scoping."""

from accounts.models import UserRole
from accounts.permissions import HasRolePermission
from django.db.models import Q
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, viewsets

from orders.models import Customer, SalesOrder
from orders.serializers import CustomerSerializer, SalesOrderSerializer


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
    """Create, list, and validate customer sales orders."""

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
