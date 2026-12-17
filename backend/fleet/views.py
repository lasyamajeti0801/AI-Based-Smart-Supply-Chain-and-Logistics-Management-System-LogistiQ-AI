"""Fleet vehicle and driver registration and assignment API views."""

from __future__ import annotations

import dataclasses

from accounts.permissions import HasRolePermission
from django.db.models import Sum
from django.utils import timezone
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from fleet.models import (
    Driver,
    FuelLog,
    MaintenanceRecord,
    MaintenanceStatus,
    Vehicle,
    VehicleStatus,
)
from fleet.serializers import (
    DriverSerializer,
    FuelLogSerializer,
    MaintenanceRecordSerializer,
    VehicleSerializer,
)
from ml.predictive_maintenance.model import VehicleTelemetry, predict_vehicle_maintenance


class VehicleViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """CRUD APIs for fleet vehicles with tenant isolation and RBAC."""

    queryset = Vehicle.objects.all()
    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "vehicle_type"]
    search_fields = ["registration_number", "make_model"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve", "predictive_maintenance"}:
            return "fleet:read"
        return "fleet:write"

    @action(detail=False, methods=["get"], url_path="predictive-maintenance")
    def predictive_maintenance(self, request: Request) -> Response:
        vehicles = list(self.get_queryset().prefetch_related("maintenance_records"))
        telemetry: list[VehicleTelemetry] = []
        for v in vehicles:
            recs = list(v.maintenance_records.all())
            breakdowns = sum(1 for r in recs if r.is_breakdown)
            completed = [r for r in recs if r.status == MaintenanceStatus.COMPLETED]
            last_service_odo = max((r.odometer_at_service_km for r in completed), default=0.0)
            km_since = max(0.0, v.odometer_km - last_service_odo)
            telemetry.append(
                VehicleTelemetry(
                    vehicle_id=str(v.id),
                    registration_number=v.registration_number,
                    odometer_km=v.odometer_km,
                    km_since_last_service=km_since,
                    vehicle_age_years=v.vehicle_age_years,
                    breakdown_count=breakdowns,
                    avg_engine_temp_c=v.avg_engine_temp_c,
                    vibration_index=v.vibration_index,
                )
            )
        preds = predict_vehicle_maintenance(telemetry)
        return Response({"results": [dataclasses.asdict(p) for p in preds]})


class DriverViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """CRUD and vehicle assignment APIs for fleet drivers."""

    queryset = Driver.objects.select_related("assigned_vehicle", "user")
    serializer_class = DriverSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["is_active"]
    search_fields = ["full_name", "license_number"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve", "predictive_maintenance"}:
            return "fleet:read"
        return "fleet:write"

    @action(detail=False, methods=["get"], url_path="predictive-maintenance")
    def predictive_maintenance(self, request: Request) -> Response:
        vehicles = list(self.get_queryset().prefetch_related("maintenance_records"))
        telemetry: list[VehicleTelemetry] = []
        for v in vehicles:
            recs = list(v.maintenance_records.all())
            breakdowns = sum(1 for r in recs if r.is_breakdown)
            completed = [r for r in recs if r.status == MaintenanceStatus.COMPLETED]
            last_service_odo = max((r.odometer_at_service_km for r in completed), default=0.0)
            km_since = max(0.0, v.odometer_km - last_service_odo)
            telemetry.append(
                VehicleTelemetry(
                    vehicle_id=str(v.id),
                    registration_number=v.registration_number,
                    odometer_km=v.odometer_km,
                    km_since_last_service=km_since,
                    vehicle_age_years=v.vehicle_age_years,
                    breakdown_count=breakdowns,
                    avg_engine_temp_c=v.avg_engine_temp_c,
                    vibration_index=v.vibration_index,
                )
            )
        preds = predict_vehicle_maintenance(telemetry)
        return Response({"results": [dataclasses.asdict(p) for p in preds]})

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


class MaintenanceRecordViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Maintenance scheduling, workshop intake, and completion APIs."""

    queryset = MaintenanceRecord.objects.select_related("vehicle")
    serializer_class = MaintenanceRecordSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["vehicle", "status", "is_breakdown", "maintenance_type"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve", "upcoming"}:
            return "fleet:read"
        return "fleet:write"

    @action(detail=False, methods=["get"])
    def upcoming(self, request: Request) -> Response:
        qs = self.get_queryset().filter(
            status__in=[MaintenanceStatus.SCHEDULED, MaintenanceStatus.IN_PROGRESS]
        ).order_by("scheduled_date")
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def start(self, request: Request, pk=None) -> Response:
        record = self.get_object()
        record.status = MaintenanceStatus.IN_PROGRESS
        record.save(update_fields=["status"])
        record.vehicle.status = VehicleStatus.MAINTENANCE
        record.vehicle.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(record).data)

    @action(detail=True, methods=["post"])
    def complete(self, request: Request, pk=None) -> Response:
        record = self.get_object()
        record.status = MaintenanceStatus.COMPLETED
        record.completed_date = timezone.now().date()
        record.save(update_fields=["status", "completed_date"])
        still_in_shop = MaintenanceRecord.objects.filter(
            vehicle=record.vehicle,
            status=MaintenanceStatus.IN_PROGRESS,
        ).exists()
        if not still_in_shop and record.vehicle.status == VehicleStatus.MAINTENANCE:
            record.vehicle.status = VehicleStatus.AVAILABLE
            record.vehicle.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(record).data)


class FuelLogViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Fuel consumption logs and operational fleet TCO analytics."""

    queryset = FuelLog.objects.select_related("vehicle")
    serializer_class = FuelLogSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["vehicle", "logged_date"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve", "cost_analytics"}:
            return "fleet:read"
        return "fleet:write"

    def perform_create(self, serializer: FuelLogSerializer) -> None:
        log = serializer.save(organization=self.request.user.organization)
        if log.odometer_km > log.vehicle.odometer_km:
            log.vehicle.odometer_km = log.odometer_km
            log.vehicle.save(update_fields=["odometer_km", "updated_at"])

    @action(detail=False, methods=["get"], url_path="cost-analytics")
    def cost_analytics(self, request: Request) -> Response:
        org = request.user.organization
        fuel_qs = self.get_queryset()
        maint_qs = MaintenanceRecord.objects.filter(organization=org)

        fuel_aggs = fuel_qs.aggregate(
            total_liters=Sum("liters"),
            total_fuel_cost=Sum("total_cost"),
            total_distance_km=Sum("distance_since_last_km"),
        )
        maint_aggs = maint_qs.aggregate(total_maintenance_cost=Sum("cost"))

        total_liters = float(fuel_aggs["total_liters"] or 0.0)
        total_fuel_cost = float(fuel_aggs["total_fuel_cost"] or 0.0)
        total_distance_km = float(fuel_aggs["total_distance_km"] or 0.0)
        total_maint_cost = float(maint_aggs["total_maintenance_cost"] or 0.0)
        total_tco = round(total_fuel_cost + total_maint_cost, 2)

        by_vehicle: list[dict] = []
        for veh in Vehicle.objects.filter(organization=org).order_by("registration_number"):
            vf = fuel_qs.filter(vehicle=veh).aggregate(
                liters=Sum("liters"),
                cost=Sum("total_cost"),
                dist=Sum("distance_since_last_km"),
            )
            vm = maint_qs.filter(vehicle=veh).aggregate(cost=Sum("cost"))
            v_fuel = float(vf["cost"] or 0.0)
            v_maint = float(vm["cost"] or 0.0)
            v_liters = float(vf["liters"] or 0.0)
            v_dist = float(vf["dist"] or 0.0)
            by_vehicle.append(
                {
                    "vehicle_id": str(veh.id),
                    "registration_number": veh.registration_number,
                    "make_model": veh.make_model,
                    "fuel_cost": round(v_fuel, 2),
                    "maintenance_cost": round(v_maint, 2),
                    "total_operational_cost": round(v_fuel + v_maint, 2),
                    "distance_km": round(v_dist, 1),
                    "km_per_liter": round(v_dist / v_liters, 2) if v_liters > 0 else 0.0,
                }
            )

        return Response(
            {
                "total_liters": round(total_liters, 2),
                "total_fuel_cost": round(total_fuel_cost, 2),
                "total_maintenance_cost": round(total_maint_cost, 2),
                "total_operational_cost": total_tco,
                "total_distance_km": round(total_distance_km, 1),
                "avg_km_per_liter": round(total_distance_km / total_liters, 2) if total_liters > 0 else 0.0,
                "cost_per_km": round(total_tco / total_distance_km, 3) if total_distance_km > 0 else 0.0,
                "vehicles": by_vehicle,
            }
        )
