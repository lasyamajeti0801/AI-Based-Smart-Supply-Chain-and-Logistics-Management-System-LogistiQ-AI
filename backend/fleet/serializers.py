"""Serializers for fleet vehicles, drivers, maintenance logs, and fuel analytics."""

from __future__ import annotations

from rest_framework import serializers

from fleet.models import Driver, FuelLog, MaintenanceRecord, Vehicle


class VehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = (
            "id",
            "organization",
            "registration_number",
            "make_model",
            "vehicle_type",
            "capacity_kg",
            "odometer_km",
            "vehicle_age_years",
            "avg_engine_temp_c",
            "vibration_index",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "organization", "created_at", "updated_at")


class DriverSerializer(serializers.ModelSerializer):
    vehicle_registration = serializers.CharField(
        source="assigned_vehicle.registration_number", read_only=True, default=""
    )

    class Meta:
        model = Driver
        fields = (
            "id",
            "organization",
            "user",
            "full_name",
            "license_number",
            "phone",
            "assigned_vehicle",
            "vehicle_registration",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")
        extra_kwargs = {
            "phone": {"required": False, "allow_blank": True, "default": ""},
        }

    def validate_assigned_vehicle(self, vehicle: Vehicle | None) -> Vehicle | None:
        request = self.context.get("request")
        if vehicle and request and request.user.organization_id != vehicle.organization_id:
            raise serializers.ValidationError("Vehicle must belong to the same organization.")
        return vehicle


class MaintenanceRecordSerializer(serializers.ModelSerializer):
    vehicle_registration = serializers.CharField(source="vehicle.registration_number", read_only=True)

    class Meta:
        model = MaintenanceRecord
        fields = (
            "id",
            "organization",
            "vehicle",
            "vehicle_registration",
            "maintenance_type",
            "scheduled_date",
            "completed_date",
            "cost",
            "odometer_at_service_km",
            "is_breakdown",
            "status",
            "notes",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")
        extra_kwargs = {
            "notes": {"required": False, "allow_blank": True, "default": ""},
        }

    def validate_vehicle(self, vehicle: Vehicle) -> Vehicle:
        request = self.context.get("request")
        if request and request.user.organization_id != vehicle.organization_id:
            raise serializers.ValidationError("Vehicle must belong to the same organization.")
        return vehicle


class FuelLogSerializer(serializers.ModelSerializer):
    vehicle_registration = serializers.CharField(source="vehicle.registration_number", read_only=True)

    class Meta:
        model = FuelLog
        fields = (
            "id",
            "organization",
            "vehicle",
            "vehicle_registration",
            "logged_date",
            "liters",
            "total_cost",
            "odometer_km",
            "distance_since_last_km",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")

    def validate_vehicle(self, vehicle: Vehicle) -> Vehicle:
        request = self.context.get("request")
        if request and request.user.organization_id != vehicle.organization_id:
            raise serializers.ValidationError("Vehicle must belong to the same organization.")
        return vehicle
