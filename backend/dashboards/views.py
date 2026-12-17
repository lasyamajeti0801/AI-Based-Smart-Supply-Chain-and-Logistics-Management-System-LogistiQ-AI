"""Role-based dashboard views backed by real database records."""

from accounts.models import User
from accounts.permissions import IsSuperAdmin
from django.db.models import Count
from drf_spectacular.utils import extend_schema
from organizations.models import Organization
from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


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
