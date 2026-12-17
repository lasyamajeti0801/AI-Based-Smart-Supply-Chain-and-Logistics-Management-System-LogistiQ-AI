"""Core health and metadata endpoints for LogistiQ AI."""

from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Verify API and database connectivity."""

    permission_classes = [permissions.AllowAny]

    @extend_schema(summary="Health check", responses={200: dict})
    def get(self, request: Request) -> Response:
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            db_ok = False
        code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(
            {
                "status": "healthy" if db_ok else "degraded",
                "service": "logistiq-ai-backend",
                "database": "connected" if db_ok else "error",
            },
            status=code,
        )


class ApiRootView(APIView):
    """Return top-level API metadata and documentation links."""

    permission_classes = [permissions.AllowAny]

    @extend_schema(summary="API root metadata", responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(
            {
                "name": "LogistiQ AI API",
                "version": "1.0.0",
                "docs": "/api/docs/",
                "schema": "/api/schema/",
                "health": "/api/health/",
            }
        )
