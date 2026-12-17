"""Delivery scheduling, assignment workflow, and Proof of Delivery API views."""

from __future__ import annotations

import csv

from accounts.models import User, UserRole
from accounts.permissions import HasRolePermission
from django.db.models import Avg, F, Sum
from django.http import HttpResponse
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
from ml.route_optimization.geo import Waypoint
from ml.route_optimization.ortools_vrp import compare_routing_algorithms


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
        if self.action in {"list", "retrieve", "agents", "performance_report", "export_csv"}:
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

    @action(detail=False, methods=["get"], url_path="performance-report")
    def performance_report(self, request: Request) -> Response:
        qs = self.get_queryset()
        total = qs.count()
        delivered_qs = qs.filter(status=DeliveryStatus.DELIVERED)
        delivered = delivered_qs.count()
        failed = qs.filter(status=DeliveryStatus.FAILED).count()
        on_time = delivered_qs.filter(
            actual_delivered_at__isnull=False,
            actual_delivered_at__lte=F("scheduled_window_end"),
        ).count()
        pod_count = delivered_qs.filter(proof_of_delivery__isnull=False).count()
        aggs = qs.aggregate(avg_dist=Avg("distance_km"), total_cost=Sum("estimated_cost"))

        agent_stats: dict[str, dict] = {}
        for d in qs:
            active = next((a for a in d.assignments.all() if a.is_active), None)
            if active is None:
                continue
            key = str(active.agent_id)
            bucket = agent_stats.setdefault(
                key,
                {
                    "agent_id": key,
                    "agent_name": active.agent.full_name,
                    "assigned": 0,
                    "delivered": 0,
                    "on_time": 0,
                },
            )
            bucket["assigned"] += 1
            if d.status == DeliveryStatus.DELIVERED:
                bucket["delivered"] += 1
                if d.actual_delivered_at and d.actual_delivered_at <= d.scheduled_window_end:
                    bucket["on_time"] += 1

        return Response(
            {
                "total_deliveries": total,
                "delivered_count": delivered,
                "failed_count": failed,
                "on_time_count": on_time,
                "on_time_rate_pct": round((on_time / delivered) * 100.0, 2) if delivered else 0.0,
                "pod_compliance_pct": round((pod_count / delivered) * 100.0, 2) if delivered else 0.0,
                "avg_distance_km": round(float(aggs["avg_dist"] or 0.0), 2),
                "total_estimated_cost": float(aggs["total_cost"] or 0.0),
                "agent_leaderboard": list(agent_stats.values()),
            }
        )

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request: Request) -> HttpResponse:
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="deliveries_report.csv"'
        writer = csv.writer(response)
        writer.writerow(["delivery_number", "recipient_name", "status", "distance_km", "estimated_cost"])
        for d in self.get_queryset():
            writer.writerow([d.delivery_number, d.recipient_name, d.status, d.distance_km, d.estimated_cost])
        return response

    @action(detail=False, methods=["post"], url_path="optimize-route")
    def optimize_route(self, request: Request) -> Response:
        num_vehicles = int(request.data.get("num_vehicles", 1))
        vehicle_capacity = int(request.data.get("vehicle_capacity", 100))
        cost_per_km = float(request.data.get("cost_per_km", 1.8))

        raw_stops = request.data.get("waypoints")
        waypoints: list[Waypoint] = []
        if isinstance(raw_stops, list) and len(raw_stops) >= 2:
            try:
                for idx, s in enumerate(raw_stops):
                    waypoints.append(
                        Waypoint(
                            id=str(s.get("id", f"STOP-{idx}")),
                            name=str(s.get("name", f"Stop {idx}")),
                            lat=float(s["lat"]),
                            lng=float(s["lng"]),
                            demand_units=int(s.get("demand_units", 0 if idx == 0 else 10)),
                            service_minutes=int(s.get("service_minutes", 10)),
                            time_window_start_min=int(s.get("time_window_start_min", 0)),
                            time_window_end_min=int(s.get("time_window_end_min", 1440)),
                        )
                    )
            except (KeyError, TypeError, ValueError) as exc:
                return Response({"detail": f"Invalid waypoint payload: {exc}"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # Build waypoints automatically from scheduled/assigned deliveries with coordinates
            deliveries = (
                self.get_queryset()
                .filter(
                    status__in=[DeliveryStatus.SCHEDULED, DeliveryStatus.ASSIGNED],
                    destination_lat__isnull=False,
                    destination_lng__isnull=False,
                )
                .order_by("scheduled_window_start")
            )
            if not deliveries.exists():
                return Response(
                    {"detail": "Provide at least 2 waypoints (depot + stops) or deliveries with lat/lng coordinates."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            depot = request.data.get("depot") or {"lat": 30.2672, "lng": -97.7431, "name": "Central Warehouse"}
            waypoints.append(
                Waypoint(
                    id="DEPOT",
                    name=str(depot.get("name", "Central Warehouse")),
                    lat=float(depot["lat"]),
                    lng=float(depot["lng"]),
                    demand_units=0,
                )
            )
            for d in deliveries:
                waypoints.append(
                    Waypoint(
                        id=d.delivery_number,
                        name=d.recipient_name,
                        lat=float(d.destination_lat),
                        lng=float(d.destination_lng),
                        demand_units=10,
                    )
                )

        try:
            comparison = compare_routing_algorithms(
                waypoints,
                num_vehicles=num_vehicles,
                vehicle_capacity=vehicle_capacity,
                cost_per_km=cost_per_km,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "waypoints": [{"id": w.id, "name": w.name, "lat": w.lat, "lng": w.lng, "demand_units": w.demand_units} for w in waypoints],
                **comparison,
            }
        )
