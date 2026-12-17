"""Serializers for deliveries, assignments, and proof of delivery."""

from __future__ import annotations

import uuid

from rest_framework import serializers

from deliveries.models import Delivery, DeliveryAssignment, ProofOfDelivery


class DeliveryAssignmentSerializer(serializers.ModelSerializer):
    agent_email = serializers.EmailField(source="agent.email", read_only=True)
    agent_name = serializers.CharField(source="agent.full_name", read_only=True)

    class Meta:
        model = DeliveryAssignment
        fields = (
            "id",
            "delivery",
            "agent",
            "agent_email",
            "agent_name",
            "vehicle_label",
            "assigned_by",
            "assigned_at",
            "is_active",
            "notes",
        )
        read_only_fields = ("id", "delivery", "assigned_by", "assigned_at")


class ProofOfDeliverySerializer(serializers.ModelSerializer):
    delivered_by_email = serializers.EmailField(source="delivered_by.email", read_only=True)

    class Meta:
        model = ProofOfDelivery
        fields = (
            "id",
            "delivery",
            "recipient_name",
            "signature_code",
            "photo_evidence",
            "delivered_by",
            "delivered_by_email",
            "captured_at",
            "notes",
        )
        read_only_fields = ("id", "delivery", "delivered_by", "captured_at")


class DeliverySerializer(serializers.ModelSerializer):
    assignments = DeliveryAssignmentSerializer(many=True, read_only=True)
    proof_of_delivery = ProofOfDeliverySerializer(read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True, default="")
    sales_order_number = serializers.CharField(source="sales_order.order_number", read_only=True, default="")

    class Meta:
        model = Delivery
        fields = (
            "id",
            "organization",
            "delivery_number",
            "sales_order",
            "sales_order_number",
            "warehouse",
            "warehouse_code",
            "recipient_name",
            "destination_address",
            "destination_lat",
            "destination_lng",
            "scheduled_window_start",
            "scheduled_window_end",
            "actual_delivered_at",
            "status",
            "distance_km",
            "estimated_cost",
            "notes",
            "assignments",
            "proof_of_delivery",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "organization", "actual_delivered_at", "created_at", "updated_at")
        extra_kwargs = {
            "delivery_number": {"required": False, "allow_blank": True},
            "notes": {"required": False, "allow_blank": True, "default": ""},
        }

    def validate(self, attrs: dict) -> dict:
        start = attrs.get("scheduled_window_start") or getattr(self.instance, "scheduled_window_start", None)
        end = attrs.get("scheduled_window_end") or getattr(self.instance, "scheduled_window_end", None)
        if start and end and end <= start:
            raise serializers.ValidationError({"scheduled_window_end": "Window end must be after start."})
        return attrs

    def create(self, validated_data: dict) -> Delivery:
        if not validated_data.get("delivery_number"):
            validated_data["delivery_number"] = f"DEL-{uuid.uuid4().hex[:8].upper()}"
        return super().create(validated_data)
