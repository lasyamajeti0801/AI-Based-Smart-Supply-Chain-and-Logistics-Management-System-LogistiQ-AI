"""Serializers for organization management."""

from rest_framework import serializers

from organizations.models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = (
            "id",
            "name",
            "slug",
            "code",
            "industry",
            "timezone",
            "currency",
            "is_active",
            "settings",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "slug", "code", "created_at", "updated_at")
