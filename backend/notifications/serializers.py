"""Serializers for notifications and notification channel preferences."""

from __future__ import annotations

from rest_framework import serializers

from notifications.models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = (
            "id",
            "organization",
            "recipient",
            "title",
            "message",
            "category",
            "severity",
            "action_url",
            "is_read",
            "read_at",
            "email_sent",
            "created_at",
        )
        read_only_fields = ("id", "organization", "read_at", "email_sent", "created_at")
        extra_kwargs = {
            "action_url": {"required": False, "allow_blank": True, "default": ""},
            "recipient": {"required": False},
        }


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = (
            "id",
            "in_app_enabled",
            "email_enabled",
            "low_stock_alerts",
            "shipment_delay_alerts",
            "maintenance_alerts",
            "supplier_risk_alerts",
            "updated_at",
        )
        read_only_fields = ("id", "updated_at")
