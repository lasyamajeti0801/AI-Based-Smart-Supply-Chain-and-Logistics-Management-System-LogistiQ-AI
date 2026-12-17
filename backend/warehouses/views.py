"""Warehouse and storage location ViewSets with capacity validation."""

from accounts.permissions import HasRolePermission
from django.db.models import Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from warehouses.models import BinAllocation, PickingStatus, PickingTask, StorageLocation, Warehouse
from warehouses.serializers import (
    BinAllocationActionSerializer,
    BinAllocationSerializer,
    PickingTaskSerializer,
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

    @action(detail=False, methods=["get"], url_path="utilization")
    def utilization_analytics(self, request: Request) -> Response:
        warehouses = self.get_queryset()
        facilities = []
        total_capacity = 0
        total_occupied = 0
        for wh in warehouses:
            total_capacity += wh.capacity
            total_occupied += wh.occupied_units
            zone_stats = list(
                wh.locations.values("zone")
                .annotate(max_cap=Sum("max_capacity"), load=Sum("current_load"))
                .order_by("zone")
            )
            facilities.append(
                {
                    "id": str(wh.id),
                    "name": wh.name,
                    "code": wh.code,
                    "capacity": wh.capacity,
                    "occupied_units": wh.occupied_units,
                    "utilization_pct": wh.utilization_pct,
                    "zones": zone_stats,
                    "completed_picking_tasks": wh.picking_tasks.filter(
                        status=PickingStatus.COMPLETED
                    ).count(),
                }
            )
        overall_pct = round((total_occupied / total_capacity) * 100, 2) if total_capacity else 0.0
        return Response(
            {
                "summary": {
                    "total_warehouses": len(facilities),
                    "total_capacity": total_capacity,
                    "total_occupied": total_occupied,
                    "overall_utilization_pct": overall_pct,
                },
                "facilities": facilities,
            }
        )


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


class PickingTaskViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Warehouse picking and packing state-machine workflow API."""

    queryset = PickingTask.objects.select_related("warehouse", "assigned_to").all()
    serializer_class = PickingTaskSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["warehouse", "status", "assigned_to"]
    search_fields = ["order_reference"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "warehouses:read"
        return "warehouses:write"

    @action(detail=True, methods=["post"], url_path="start-picking")
    def start_picking(self, request: Request, pk=None) -> Response:
        task = self.get_object()
        if task.status != PickingStatus.PENDING:
            return Response(
                {"detail": f"Cannot start picking from status {task.status}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        task.status = PickingStatus.PICKING
        task.assigned_to = task.assigned_to or request.user
        task.save(update_fields=["status", "assigned_to"])
        return Response(PickingTaskSerializer(task).data)

    @action(detail=True, methods=["post"], url_path="pack")
    def pack(self, request: Request, pk=None) -> Response:
        task = self.get_object()
        if task.status != PickingStatus.PICKING:
            return Response(
                {"detail": f"Cannot pack task from status {task.status}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        task.status = PickingStatus.PACKED
        if "packing_notes" in request.data:
            task.packing_notes = str(request.data["packing_notes"])
        task.save(update_fields=["status", "packing_notes"])
        return Response(PickingTaskSerializer(task).data)

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request: Request, pk=None) -> Response:
        task = self.get_object()
        if task.status != PickingStatus.PACKED:
            return Response(
                {"detail": f"Task must be PACKED before completion (current: {task.status})."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        task.status = PickingStatus.COMPLETED
        task.completed_at = timezone.now()
        task.save(update_fields=["status", "completed_at"])
        return Response(PickingTaskSerializer(task).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request: Request, pk=None) -> Response:
        task = self.get_object()
        if task.status == PickingStatus.COMPLETED:
            return Response(
                {"detail": "Completed tasks cannot be cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        task.status = PickingStatus.CANCELLED
        task.save(update_fields=["status"])
        return Response(PickingTaskSerializer(task).data)
