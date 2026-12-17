"""Delivery scheduling and fulfillment API views."""

from __future__ import annotations

from accounts.models import UserRole
from accounts.permissions import HasRolePermission
from django.utils.dateparse import parse_datetime
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from deliveries.models import Delivery, DeliveryStatus
from deliveries.serializers import DeliverySerializer


class DeliveryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """CRUD and scheduling APIs for deliveries with agent/tenant scoping."""

    queryset = Delivery.objects.select_related("warehouse", "sales_order").prefetch_related(
        "assignments__agent",
        "proof_of_delivery",
    )
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "warehouse"]
    search_fields = ["delivery_number", "recipient_name", "destination_address"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve"}:
            return "deliveries:read"
        return "deliveries:write"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == UserRole.DELIVERY_AGENT:
            qs = qs.filter(assignments__agent=user, assignments__is_active=True).distinct()
        return qs

    @action(detail=True, methods=["post"])
    def reschedule(self, request: Request, pk=None) -> Response:
        delivery = self.get_object()
        if delivery.status in {DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED}:
            return Response(
                {"detail": f"Cannot reschedule a delivery in {delivery.status} status."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        start_raw = request.data.get("scheduled_window_start")
        end_raw = request.data.get("scheduled_window_end")
        start = parse_datetime(str(start_raw)) if start_raw else None
        end = parse_datetime(str(end_raw)) if end_raw else None
        if not start or not end or end <= start:
            return Response(
                {"detail": "Valid ISO scheduled_window_start and scheduled_window_end (end > start) required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        delivery.scheduled_window_start = start
        delivery.scheduled_window_end = end
        delivery.save(update_fields=["scheduled_window_start", "scheduled_window_end", "updated_at"])
        return Response(self.get_serializer(delivery).data)
