"""Shipment tracking CRUD and checkpoint event management API views."""

from __future__ import annotations

import dataclasses

from accounts.permissions import HasRolePermission
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from ml.route_optimization.geo import haversine_km
from shipments.eta import predict_shipment_eta
from shipments.models import Shipment, ShipmentEvent, ShipmentStatus
from shipments.serializers import ShipmentEventSerializer, ShipmentSerializer


class ShipmentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Multi-tenant shipment tracking, checkpoint logging, and tracking lookup APIs."""

    queryset = Shipment.objects.select_related("delivery", "vehicle").prefetch_related("events")
    serializer_class = ShipmentSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "carrier_name"]
    search_fields = ["tracking_number", "origin_name", "destination_name"]

    @property
    def required_capability(self) -> str:
        if self.action in {"list", "retrieve", "by_tracking", "eta_prediction"}:
            return "shipments:read"
        return "shipments:write"

    @action(detail=False, methods=["get"], url_path=r"track/(?P<tracking_number>[^/.]+)")
    def by_tracking(self, request: Request, tracking_number: str) -> Response:
        shipment = self.get_queryset().filter(tracking_number=tracking_number).first()
        if shipment is None:
            return Response({"detail": "Tracking number not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(shipment).data)

    @action(detail=True, methods=["post"], url_path="record-event")
    @transaction.atomic
    def record_event(self, request: Request, pk=None) -> Response:
        shipment = self.get_object()
        serializer = ShipmentEventSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event: ShipmentEvent = serializer.save(
            organization=shipment.organization,
            shipment=shipment,
            recorded_by=request.user,
        )

        shipment.status = event.status_after
        if event.latitude is not None and event.longitude is not None:
            shipment.current_lat = event.latitude
            shipment.current_lng = event.longitude
            shipment.remaining_distance_km = round(
                haversine_km(
                    event.latitude,
                    event.longitude,
                    shipment.destination_lat,
                    shipment.destination_lng,
                )
                * 1.2,
                2,
            )

        if event.status_after == ShipmentStatus.IN_TRANSIT and shipment.dispatched_at is None:
            shipment.dispatched_at = timezone.now()
        if event.status_after == ShipmentStatus.DELIVERED:
            shipment.delivered_at = timezone.now()
            shipment.remaining_distance_km = 0.0

        eta_res = predict_shipment_eta(shipment)
        shipment.predicted_eta = parse_datetime(eta_res.predicted_eta)
        shipment.save()

        channel_layer = get_channel_layer()
        if channel_layer is not None:
            async_to_sync(channel_layer.group_send)(
                f"shipment_{shipment.tracking_number}",
                {
                    "type": "shipment.update",
                    "payload": {
                        "tracking_number": shipment.tracking_number,
                        "status": shipment.status,
                        "current_lat": shipment.current_lat,
                        "current_lng": shipment.current_lng,
                        "remaining_distance_km": shipment.remaining_distance_km,
                        "predicted_eta": eta_res.predicted_eta,
                        "delay_risk_tier": eta_res.delay_risk_tier,
                        "location_name": event.location_name,
                        "event_type": event.event_type,
                    },
                },
            )

        return Response(
            {
                "event": ShipmentEventSerializer(event).data,
                "shipment": self.get_serializer(shipment).data,
                "eta_prediction": dataclasses.asdict(eta_res),
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="eta-prediction")
    def eta_prediction(self, request: Request, pk=None) -> Response:
        shipment = self.get_object()
        traffic = float(request.query_params.get("traffic_factor", 1.0))
        weather = float(request.query_params.get("weather_factor", 1.0))
        result = predict_shipment_eta(shipment, traffic_factor=traffic, weather_factor=weather)
        return Response(dataclasses.asdict(result))
