"""Reusable tenant-scoping mixins for multi-organization DRF views."""

from __future__ import annotations

from accounts.models import UserRole
from django.db.models import QuerySet
from rest_framework import exceptions

from organizations.middleware import TenantHeaderPermission


class TenantScopedMixin:
    """Filter querysets by user's organization and assign organization on save."""

    organization_field = "organization"

    def get_permissions(self):
        perms = super().get_permissions()  # type: ignore[misc]
        return [*perms, TenantHeaderPermission()]

    def get_queryset(self) -> QuerySet:
        qs = super().get_queryset()  # type: ignore[misc]
        user = self.request.user  # type: ignore[attr-defined]
        if not user.is_authenticated:
            return qs.none()
        if user.role == UserRole.SUPER_ADMIN:
            org_override = self.request.query_params.get("organization_id")  # type: ignore[attr-defined]
            if org_override:
                return qs.filter(**{f"{self.organization_field}_id": org_override})
            return qs
        if not user.organization_id:
            return qs.none()
        return qs.filter(**{f"{self.organization_field}_id": user.organization_id})

    def perform_create(self, serializer) -> None:
        user = self.request.user  # type: ignore[attr-defined]
        if user.role == UserRole.SUPER_ADMIN and "organization" in serializer.validated_data:
            serializer.save()
            return
        if not user.organization_id:
            raise exceptions.PermissionDenied("User must belong to an organization.")
        serializer.save(**{self.organization_field: user.organization})
