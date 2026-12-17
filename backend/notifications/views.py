"""Notification feed, read-state, and user preference API views."""

from __future__ import annotations

from accounts.models import UserRole
from django.utils import timezone
from organizations.mixins import TenantHeaderPermission, TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import (
    Notification,
    NotificationCategory,
    NotificationPreference,
    NotificationSeverity,
)
from notifications.serializers import NotificationPreferenceSerializer, NotificationSerializer
from notifications.services import dispatch_notification


class NotificationViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """User-scoped in-app notifications with read/unread state actions."""

    queryset = Notification.objects.select_related("recipient")
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["category", "severity", "is_read"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role != UserRole.SUPER_ADMIN:
            qs = qs.filter(recipient=user)
        return qs

    def perform_create(self, serializer: NotificationSerializer) -> None:
        recipient = serializer.validated_data.get("recipient") or self.request.user
        serializer.save(organization=self.request.user.organization, recipient=recipient)

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request: Request) -> Response:
        return Response({"unread_count": self.get_queryset().filter(is_read=False).count()})

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request: Request, pk=None) -> Response:
        notif = self.get_object()
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = timezone.now()
            notif.save(update_fields=["is_read", "read_at"])
        return Response(self.get_serializer(notif).data)

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request: Request) -> Response:
        now = timezone.now()
        updated = self.get_queryset().filter(is_read=False).update(is_read=True, read_at=now)
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="dispatch")
    def dispatch_alert(self, request: Request) -> Response:
        title = str(request.data.get("title", "")).strip()
        message = str(request.data.get("message", "")).strip()
        if not title or not message:
            return Response(
                {"detail": "title and message are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        notif = dispatch_notification(
            recipient=request.user,
            title=title,
            message=message,
            category=str(request.data.get("category", NotificationCategory.SYSTEM)),
            severity=str(request.data.get("severity", NotificationSeverity.INFO)),
            action_url=str(request.data.get("action_url", "")),
        )
        if notif is None:
            return Response({"dispatched": False, "detail": "Suppressed by user preferences."})
        return Response(
            {"dispatched": True, "notification": self.get_serializer(notif).data},
            status=status.HTTP_201_CREATED,
        )


class NotificationPreferenceView(APIView):
    """Get or update the authenticated user's notification channel preferences."""

    permission_classes = [permissions.IsAuthenticated, TenantHeaderPermission]

    def get(self, request: Request) -> Response:
        pref, _ = NotificationPreference.objects.get_or_create(
            user=request.user,
            defaults={"organization": request.user.organization},
        )
        return Response(NotificationPreferenceSerializer(pref).data)

    def put(self, request: Request) -> Response:
        pref, _ = NotificationPreference.objects.get_or_create(
            user=request.user,
            defaults={"organization": request.user.organization},
        )
        serializer = NotificationPreferenceSerializer(pref, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
