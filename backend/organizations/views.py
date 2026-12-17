"""Organization API endpoints with tenant and role enforcement."""

from accounts.models import UserRole
from accounts.permissions import IsOrgAdminOrSuperAdmin, IsSameOrganization
from rest_framework import permissions, viewsets

from organizations.models import Organization
from organizations.serializers import OrganizationSerializer


class OrganizationViewSet(viewsets.ModelViewSet):
    """Manage organizations (Super Admin manages all; Org Admin manages own)."""

    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer

    def get_permissions(self):
        if self.action in {"create", "destroy"}:
            return [permissions.IsAuthenticated(), IsOrgAdminOrSuperAdmin()]
        return [permissions.IsAuthenticated(), IsSameOrganization()]

    def get_queryset(self):
        user = self.request.user
        if user.role == UserRole.SUPER_ADMIN:
            return Organization.objects.all()
        if user.organization_id:
            return Organization.objects.filter(id=user.organization_id)
        return Organization.objects.none()
