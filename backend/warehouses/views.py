"""Warehouse and storage location ViewSets with capacity validation."""

from accounts.permissions import HasRolePermission
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from warehouses.models import BinAllocation, StorageLocation, Warehouse
from warehouses.serializers import (
    BinAllocationActionSerializer,
    BinAllocationSerializer,
    StorageLocationSerializer,
    WarehouseCapacitySerializer,
    WarehouseSerializer,
)
from warehouses.services import (
    WarehouseCapacityExceededError,
    allocate_to_bin,
    release_from_bin,
)


class WarehouseViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage warehouse facilities and capacity limits."""

    queryset = Warehouse.objects.all()
    serializer_class = WarehouseSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["country", "is_active"]
    search_fields = ["name", "code", "city"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "warehouses:read"
        return "warehouses:write"

    @action(detail=True, methods=["patch"], url_path="capacity")
    @extend_schema(request=WarehouseCapacitySerializer, responses={200: WarehouseSerializer})
    def update_capacity(self, request: Request, pk=None) -> Response:
        warehouse = self.get_object()
        serializer = WarehouseCapacitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_capacity = serializer.validated_data.get("capacity", warehouse.capacity)
        new_occupied = serializer.validated_data.get("occupied_units", warehouse.occupied_units)
        if new_occupied > new_capacity:
            return Response(
                {"detail": "occupied_units cannot exceed warehouse capacity."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        warehouse.capacity = new_capacity
        warehouse.occupied_units = new_occupied
        warehouse.save(update_fields=["capacity", "occupied_units"])
        return Response(WarehouseSerializer(warehouse).data)


class StorageLocationViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage storage zones, racks, shelves, and bins."""

    queryset = StorageLocation.objects.select_related("warehouse").all()
    serializer_class = StorageLocationSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["warehouse", "zone", "is_active"]
    search_fields = ["bin_code", "zone"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "warehouses:read"
        return "warehouses:write"


class BinAllocationViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Manage SKU-to-bin allocations and releases."""

    queryset = BinAllocation.objects.select_related("location", "product").all()
    serializer_class = BinAllocationSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["location", "product"]

    @property
    def required_capability(self) -> str:
        if self.action in {"allocate", "release"}:
            return "warehouses:write"
        return "warehouses:read"

    @action(detail=False, methods=["post"], url_path="allocate")
    @extend_schema(request=BinAllocationActionSerializer, responses={200: BinAllocationSerializer})
    def allocate(self, request: Request) -> Response:
        serializer = BinAllocationActionSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            alloc = allocate_to_bin(
                organization=request.user.organization,
                location=serializer.validated_data["location_obj"],
                product=serializer.validated_data["product_obj"],
                quantity=serializer.validated_data["quantity"],
            )
        except (WarehouseCapacityExceededError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BinAllocationSerializer(alloc).data)

    @action(detail=False, methods=["post"], url_path="release")
    @extend_schema(request=BinAllocationActionSerializer, responses={200: BinAllocationSerializer})
    def release(self, request: Request) -> Response:
        serializer = BinAllocationActionSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            alloc = release_from_bin(
                location=serializer.validated_data["location_obj"],
                product=serializer.validated_data["product_obj"],
                quantity=serializer.validated_data["quantity"],
            )
        except (WarehouseCapacityExceededError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BinAllocationSerializer(alloc).data)
