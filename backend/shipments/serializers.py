"""Serializers for shipments and checkpoint tracking events."""

from __future__ import annotations

import uuid

from rest_framework import serializers

from ml.route_optimization.geo import haversine_km
from shipments.models import Shipment, ShipmentEvent


class ShipmentEventSerializer(serializers.ModelSerializer):
    recorded_by_email = serializers.EmailField(source="recorded_by.email", read_only=True, default="")

    class Meta:
        model = ShipmentEvent
        fields = (
            "id",
            "shipment",
            "event_type",
            "location_name",
            "latitude",
            "longitude",
            "status_after",
            "notes",
            "recorded_by",
            "recorded_by_email",
            "occurred_at",
        )
        read_only_fields = ("id", "shipment", "recorded_by", "occurred_at")
        extra_kwargs = {
            "notes": {"required": False, "allow_blank": True, "default": ""},
        }


class ShipmentSerializer(serializers.ModelSerializer):
    events = ShipmentEventSerializer(many=True, read_only=True)
    vehicle_registration = serializers.CharField(
        source="vehicle.registration_number", read_only=True, default=""
    )

    class Meta:
        model = Shipment
        fields = (
            "id",
            "organization",
            "tracking_number",
            "delivery",
            "vehicle",
            "vehicle_registration",
            "carrier_name",
            "origin_name",
            "origin_lat",
            "origin_lng",
            "destination_name",
            "destination_lat",
            "destination_lng",
            "current_lat",
            "current_lng",
            "total_distance_km",
            "remaining_distance_km",
            "average_speed_kmh",
            "status",
            "dispatched_at",
            "scheduled_eta",
            "predicted_eta",
            "delivered_at",
            "events",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "organization",
            "dispatched_at",
            "predicted_eta",
            "delivered_at",
            "created_at",
            "updated_at",
        )
        extra_kwargs = {
            "tracking_number": {"required": False, "allow_blank": True},
        }

    def create(self, validated_data: dict) -> Shipment:
        if not validated_data.get("tracking_number"):
            validated_data["tracking_number"] = f"TRK-{uuid.uuid4().hex[:8].upper()}"
        o_lat = validated_data.get("origin_lat", 30.2672)
        o_lng = validated_data.get("origin_lng", -97.7431)
        d_lat = validated_data.get("destination_lat", 30.39)
        d_lng = validated_data.get("destination_lng", -97.72)
        if not validated_data.get("total_distance_km"):
            dist = round(haversine_km(o_lat, o_lng, d_lat, d_lng) * 1.2, 2)
            validated_data["total_distance_km"] = dist
            validated_data["remaining_distance_km"] = dist
        if validated_data.get("current_lat") is None:
            validated_data["current_lat"] = o_lat
            validated_data["current_lng"] = o_lng
        return super().create(validated_data)
