"""Tenant header verification and organization context helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from accounts.models import UserRole
from rest_framework import permissions

if TYPE_CHECKING:
    from rest_framework.request import Request
    from rest_framework.views import APIView


class TenantHeaderPermission(permissions.BasePermission):
    """Prevent non-super-admin users from spoofing another tenant via X-Organization-ID."""

    message = "Cross-organization access via X-Organization-ID is forbidden."

    def has_permission(self, request: Request, view: APIView) -> bool:
        header_org = request.headers.get("X-Organization-ID")
        if not header_org:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return True
        if user.role == UserRole.SUPER_ADMIN:
            return True
        return bool(user.organization_id and str(user.organization_id) == header_org.strip())
