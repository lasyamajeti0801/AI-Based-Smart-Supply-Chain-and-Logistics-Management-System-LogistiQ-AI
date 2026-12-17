"""Delivery scheduling, assignment workflow, and Proof of Delivery API views."""

from __future__ import annotations

from accounts.models import User, UserRole
from accounts.permissions import HasRolePermission
from django.utils.dateparse import parse_datetime
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from deliveries.models import Delivery, DeliveryStatus
from deliveries.serializers import (
    DeliveryAssignmentSerializer,
    DeliverySerializer,
    ProofOfDeliverySerializer,
)
from deliveries.services import (
    assign_delivery_agent,
    capture_proof_of_delivery,
    transition_delivery_status,
)


class DeliveryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """CRUD, scheduling, dispatch, and Proof of Delivery APIs."""

    queryset = Delivery.objects.select_related("warehouse", "sales_order").prefetch_related(
        "assignments__agent",
        "proof_of_delivery",
    )
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filterset_fields = ["status", "warehouse"]
    search_fields = ["delivery_number", "recipient_name", "destination_address"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve", "agents"}:
            return "deliveries:read"
        return "deliveries:write"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == UserRole.DELIVERY_AGENT:
            qs = qs.filter(assignments__agent=user, assignments__is_active=True).distinct()
        return qs

    @action(detail=False, methods=["get"], url_path="agents")
    def agents(self, request: Request) -> Response:
        qs = User.objects.filter(
            organization=request.user.organization,
            role=UserRole.DELIVERY_AGENT,
            is_active=True,
        ).order_by("full_name")
        return Response(
            [{"id": str(u.id), "full_name": u.full_name, "email": u.email} for u in qs]
        )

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

    @action(detail=True, methods=["post"])
    def assign(self, request: Request, pk=None) -> Response:
        delivery = self.get_object()
        agent_id = request.data.get("agent")
        if not agent_id:
            return Response({"agent": "Agent ID is required."}, status=status.HTTP_400_BAD_REQUEST)
        agent = User.objects.filter(id=agent_id).first()
        if agent is None:
            return Response({"agent": "Agent not found."}, status=status.HTTP_404_NOT_FOUND)
        assignment = assign_delivery_agent(
            delivery=delivery,
            agent=agent,
            assigned_by=request.user,
            vehicle_label=str(request.data.get("vehicle_label", "")),
            notes=str(request.data.get("notes", "")),
        )
        return Response(DeliveryAssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="update-status")
    def update_status(self, request: Request, pk=None) -> Response:
        delivery = self.get_object()
        new_status = str(request.data.get("status", ""))
        updated = transition_delivery_status(
            delivery=delivery,
            new_status=new_status,
            notes=str(request.data.get("notes", "")),
        )
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=["post"], url_path="proof-of-delivery")
    def proof_of_delivery(self, request: Request, pk=None) -> Response:
        delivery = self.get_object()
        recipient_name = str(request.data.get("recipient_name", "")).strip()
        if not recipient_name:
            return Response({"recipient_name": "Recipient name is required."}, status=status.HTTP_400_BAD_REQUEST)
        pod = capture_proof_of_delivery(
            delivery=delivery,
            recipient_name=recipient_name,
            signature_code=str(request.data.get("signature_code", "")),
            delivered_by=request.user,
            photo_evidence=request.FILES.get("photo_evidence"),
            notes=str(request.data.get("notes", "")),
        )
        return Response(ProofOfDeliverySerializer(pod).data, status=status.HTTP_201_CREATED)
