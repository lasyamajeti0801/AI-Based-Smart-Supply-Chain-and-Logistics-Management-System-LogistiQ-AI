"""Role-based access control permissions and capability matrix."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rest_framework import permissions

from accounts.models import UserRole

if TYPE_CHECKING:
    from rest_framework.request import Request
    from rest_framework.views import APIView

ROLE_CAPABILITIES: dict[str, set[str]] = {
    UserRole.SUPER_ADMIN: {"*"},
    UserRole.ORG_ADMIN: {
        "org:manage",
        "users:manage",
        "suppliers:read",
        "suppliers:write",
        "products:read",
        "products:write",
        "inventory:read",
        "inventory:write",
        "warehouses:read",
        "warehouses:write",
        "procurement:read",
        "procurement:write",
        "procurement:approve",
        "orders:read",
        "orders:write",
        "deliveries:read",
        "deliveries:write",
        "fleet:read",
        "fleet:write",
        "shipments:read",
        "shipments:write",
        "analytics:read",
        "audit:read",
        "ml:run",
    },
    UserRole.WAREHOUSE_MANAGER: {
        "warehouses:read",
        "warehouses:write",
        "inventory:read",
        "inventory:write",
        "products:read",
        "orders:read",
        "orders:write",
        "deliveries:read",
        "deliveries:write",
        "shipments:read",
        "shipments:write",
        "procurement:read",
    },
    UserRole.INVENTORY_MANAGER: {
        "inventory:read",
        "inventory:write",
        "products:read",
        "products:write",
        "warehouses:read",
        "procurement:read",
        "procurement:write",
        "ml:run",
    },
    UserRole.SUPPLIER: {
        "suppliers:read",
        "procurement:read",
        "products:read",
        "deliveries:read",
    },
    UserRole.DELIVERY_AGENT: {
        "deliveries:read",
        "deliveries:write",
        "shipments:read",
        "shipments:write",
        "fleet:read",
    },
    UserRole.CUSTOMER: {
        "products:read",
        "orders:read",
        "orders:write",
        "shipments:read",
    },
    UserRole.ANALYST: {
        "analytics:read",
        "inventory:read",
        "warehouses:read",
        "suppliers:read",
        "procurement:read",
        "orders:read",
        "deliveries:read",
        "fleet:read",
        "shipments:read",
        "ml:run",
    },
}


def get_role_capabilities(role: str) -> list[str]:
    """Return sorted capabilities granted to a role."""
    return sorted(ROLE_CAPABILITIES.get(role, set()))


def user_has_capability(user, capability: str) -> bool:
    """Check whether an authenticated user has a given capability."""
    if not user or not user.is_authenticated:
        return False
    caps = ROLE_CAPABILITIES.get(user.role, set())
    return "*" in caps or capability in caps


class HasRolePermission(permissions.BasePermission):
    """Enforce allowed_roles and/or required_capability declared on a view."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role == UserRole.SUPER_ADMIN:
            return True

        allowed_roles = getattr(view, "allowed_roles", None)
        if allowed_roles is not None and request.user.role not in allowed_roles:
            return False

        required_cap = getattr(view, "required_capability", None)
        if required_cap is not None and not user_has_capability(request.user, required_cap):
            return False

        return True


class IsSuperAdmin(permissions.BasePermission):
    """Restrict access exclusively to Super Admin users."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.SUPER_ADMIN
        )


class IsOrgAdminOrSuperAdmin(permissions.BasePermission):
    """Restrict access to Organization Admins and Super Admins."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in {UserRole.SUPER_ADMIN, UserRole.ORG_ADMIN}
        )


class IsSameOrganization(permissions.BasePermission):
    """Object-level tenant check preventing cross-organization access."""

    def has_object_permission(self, request: Request, view: APIView, obj: object) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role == UserRole.SUPER_ADMIN:
            return True
        obj_org_id = getattr(obj, "organization_id", None)
        if obj_org_id is None and hasattr(obj, "id") and obj.__class__.__name__ == "Organization":
            obj_org_id = obj.id
        return bool(request.user.organization_id and obj_org_id == request.user.organization_id)
