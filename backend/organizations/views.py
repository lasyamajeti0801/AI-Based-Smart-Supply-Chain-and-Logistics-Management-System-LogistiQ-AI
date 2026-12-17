"""Organization API endpoints with tenant and role enforcement."""

from accounts.models import UserRole
from accounts.permissions import IsOrgAdminOrSuperAdmin, IsSameOrganization
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from organizations.middleware import TenantHeaderPermission
from organizations.models import Organization
from organizations.serializers import OrganizationSerializer


class OrganizationViewSet(viewsets.ModelViewSet):
    """Manage organizations (Super Admin manages all; Org Admin manages own)."""

    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer

    def get_permissions(self):
        if self.action in {"create", "destroy"}:
            return [permissions.IsAuthenticated(), TenantHeaderPermission(), IsOrgAdminOrSuperAdmin()]
        return [permissions.IsAuthenticated(), TenantHeaderPermission(), IsSameOrganization()]

    def get_queryset(self):
        user = self.request.user
        if user.role == UserRole.SUPER_ADMIN:
            return Organization.objects.all()
        if user.organization_id:
            return Organization.objects.filter(id=user.organization_id)
        return Organization.objects.none()

    @action(detail=True, methods=["get", "patch"], url_path="settings")
    def org_settings(self, request: Request, pk=None) -> Response:
        org = self.get_object()
        if request.method == "GET":
            return Response({"id": str(org.id), "settings": org.settings})
        if request.user.role not in {UserRole.SUPER_ADMIN, UserRole.ORG_ADMIN}:
            return Response(
                {"detail": "Only administrators can modify organization settings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        new_settings = request.data.get("settings")
        if not isinstance(new_settings, dict):
            return Response(
                {"detail": "settings must be a JSON object."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        org.settings = {**org.settings, **new_settings}
        org.save(update_fields=["settings", "updated_at"])
        return Response({"id": str(org.id), "settings": org.settings})
