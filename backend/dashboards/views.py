"""Role-based dashboard views backed by real database records."""

from accounts.models import User, UserRole
from accounts.permissions import IsOrgAdminOrSuperAdmin, IsSuperAdmin
from django.db.models import Count
from drf_spectacular.utils import extend_schema
from organizations.models import Organization
from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


def _resolve_target_org(request: Request) -> Organization | None:
    if request.user.role == UserRole.SUPER_ADMIN:
        org_id = request.query_params.get("organization_id")
        if org_id:
            return Organization.objects.filter(id=org_id).first()
    return request.user.organization


class SuperAdminDashboardView(APIView):
    """Platform-wide telemetry and organization overview for Super Admins."""

    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        orgs = Organization.objects.annotate(user_count=Count("users")).order_by("-created_at")
        role_counts = list(User.objects.values("role").annotate(count=Count("id")).order_by("role"))
        return Response(
            {
                "role": "SUPER_ADMIN",
                "kpis": {
                    "total_organizations": Organization.objects.count(),
                    "active_organizations": Organization.objects.filter(is_active=True).count(),
                    "total_users": User.objects.count(),
                    "active_users": User.objects.filter(is_active=True).count(),
                },
                "role_distribution": role_counts,
                "organizations": [
                    {
                        "id": str(o.id),
                        "name": o.name,
                        "code": o.code,
                        "industry": o.industry,
                        "is_active": o.is_active,
                        "user_count": o.user_count,
                    }
                    for o in orgs[:25]
                ],
            }
        )


class OrgAdminDashboardView(APIView):
    """Organization-scoped management metrics and user roster."""

    permission_classes = [permissions.IsAuthenticated, IsOrgAdminOrSuperAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response(
                {
                    "role": request.user.role,
                    "organization": None,
                    "kpis": {"total_members": 0, "active_members": 0, "verified_members": 0},
                    "role_breakdown": [],
                    "members": [],
                }
            )
        members_qs = User.objects.filter(organization=org).order_by("-created_at")
        role_breakdown = list(members_qs.values("role").annotate(count=Count("id")).order_by("role"))
        return Response(
            {
                "role": request.user.role,
                "organization": {
                    "id": str(org.id),
                    "name": org.name,
                    "code": org.code,
                    "industry": org.industry,
                    "currency": org.currency,
                    "timezone": org.timezone,
                    "settings": org.settings,
                },
                "kpis": {
                    "total_members": members_qs.count(),
                    "active_members": members_qs.filter(is_active=True).count(),
                    "verified_members": members_qs.filter(is_verified=True).count(),
                },
                "role_breakdown": role_breakdown,
                "members": [
                    {
                        "id": str(m.id),
                        "email": m.email,
                        "full_name": m.full_name,
                        "role": m.role,
                        "is_active": m.is_active,
                    }
                    for m in members_qs[:50]
                ],
            }
        )
