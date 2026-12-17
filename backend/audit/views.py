"""Serializers and read-only ViewSet for tenant security audit logs."""

from __future__ import annotations

from accounts.permissions import HasRolePermission
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, serializers, viewsets

from audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = (
            "id",
            "organization",
            "actor",
            "actor_email",
            "action",
            "resource_path",
            "http_method",
            "status_code",
            "ip_address",
            "metadata",
            "created_at",
        )
        read_only_fields = fields


class AuditLogViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Read-only audit log explorer gated by `audit:read` capability."""

    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["http_method", "status_code", "action"]
    search_fields = ["actor_email", "resource_path", "action"]

    @property
    def required_capability(self) -> str:
        return "audit:read"
