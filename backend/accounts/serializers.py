"""Serializers for user registration, login, and profile endpoints."""

from __future__ import annotations

from django.contrib.auth import authenticate
from django.db import transaction
from organizations.models import Organization
from rest_framework import serializers

from accounts.models import User, UserRole


class OrganizationSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ("id", "name", "slug", "code", "industry", "timezone", "currency")


class UserProfileSerializer(serializers.ModelSerializer):
    organization = OrganizationSummarySerializer(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "organization",
            "is_verified",
            "created_at",
        )


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(
        choices=[r for r in UserRole.choices if r[0] != UserRole.SUPER_ADMIN],
        default=UserRole.ORG_ADMIN,
    )
    organization_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    organization_id = serializers.UUIDField(required=False)

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate(self, attrs):
        org_name = (attrs.get("organization_name") or "").strip()
        org_id = attrs.get("organization_id")
        if org_name and Organization.objects.filter(name__iexact=org_name).exists():
            raise serializers.ValidationError({"organization_name": "Organization name already exists."})
        if org_id and not Organization.objects.filter(id=org_id, is_active=True).exists():
            raise serializers.ValidationError({"organization_id": "Active organization not found."})
        return attrs

    @transaction.atomic
    def create(self, validated_data: dict) -> User:
        org_name = (validated_data.pop("organization_name", "") or "").strip()
        org_id = validated_data.pop("organization_id", None)
        password = validated_data.pop("password")

        organization = None
        if org_id:
            organization = Organization.objects.get(id=org_id)
        elif org_name:
            organization = Organization.objects.create(name=org_name)

        return User.objects.create_user(
            password=password,
            organization=organization,
            **validated_data,
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs: dict) -> dict:
        email = attrs["email"].strip().lower()
        password = attrs["password"]
        user = authenticate(username=email, password=password)
        if user is None:
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active:
            raise serializers.ValidationError("User account is disabled.")
        attrs["user"] = user
        return attrs
