"""Fleet vehicle and driver registration and assignment API views."""

from __future__ import annotations

from accounts.permissions import HasRolePermission
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from fleet.models import Driver, Vehicle, VehicleStatus
from fleet.serializers import DriverSerializer, VehicleSerializer


class VehicleViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """CRUD APIs for fleet vehicles with tenant isolation and RBAC."""

    queryset = Vehicle.objects.all()
    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "vehicle_type"]
    search_fields = ["registration_number", "make_model"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve"}:
            return "fleet:read"
        return "fleet:write"


class DriverViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """CRUD and vehicle assignment APIs for fleet drivers."""

    queryset = Driver.objects.select_related("assigned_vehicle", "user")
    serializer_class = DriverSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["is_active"]
    search_fields = ["full_name", "license_number"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve"}:
            return "fleet:read"
        return "fleet:write"

    @action(detail=True, methods=["post"], url_path="assign-vehicle")
    def assign_vehicle(self, request: Request, pk=None) -> Response:
        driver = self.get_object()
        vehicle_id = request.data.get("vehicle_id")
        if not vehicle_id:
            return Response({"vehicle_id": "vehicle_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        vehicle = Vehicle.objects.filter(id=vehicle_id, organization=driver.organization).first()
        if vehicle is None:
            return Response({"vehicle_id": "Vehicle not found in this organization."}, status=status.HTTP_404_NOT_FOUND)
        driver.assigned_vehicle = vehicle
        driver.save(update_fields=["assigned_vehicle"])
        if vehicle.status == VehicleStatus.AVAILABLE:
            vehicle.status = VehicleStatus.IN_USE
            vehicle.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(driver).data)
