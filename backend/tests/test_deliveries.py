"""Model and persistence tests for deliveries, assignments, and Proof of Delivery."""

from datetime import timedelta
from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from deliveries.models import Delivery, DeliveryAssignment, DeliveryStatus, ProofOfDelivery
from django.db import IntegrityError, transaction
from django.utils import timezone
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_delivery_assignment_and_pod_creation() -> None:
    org = Organization.objects.create(name="LogiShip")
    agent = User.objects.create_user(
        email="driver@logiship.com",
        password="Password123!",
        full_name="Driver One",
        role=UserRole.DELIVERY_AGENT,
        organization=org,
    )
    now = timezone.now()
    delivery = Delivery.objects.create(
        organization=org,
        delivery_number="DEL-001",
        recipient_name="Acme Receiving",
        destination_address="100 Dock Street, Austin, TX",
        scheduled_window_start=now + timedelta(hours=2),
        scheduled_window_end=now + timedelta(hours=5),
        distance_km=18.4,
        estimated_cost=Decimal("42.50"),
    )
    assert delivery.status == DeliveryStatus.SCHEDULED

    with pytest.raises(IntegrityError), transaction.atomic():
        Delivery.objects.create(
            organization=org,
            delivery_number="DEL-001",
            recipient_name="Duplicate",
            destination_address="Duplicate",
            scheduled_window_start=now,
            scheduled_window_end=now + timedelta(hours=1),
        )

    assignment = DeliveryAssignment.objects.create(
        organization=org,
        delivery=delivery,
        agent=agent,
        vehicle_label="VAN-12",
    )
    assert assignment.is_active is True

    pod = ProofOfDelivery.objects.create(
        organization=org,
        delivery=delivery,
        recipient_name="Alice Dock",
        signature_code="SIG-98234",
        delivered_by=agent,
    )
    assert pod.delivery == delivery


@pytest.mark.django_db
def test_delivery_scheduling_and_reschedule_api() -> None:
    org = Organization.objects.create(name="DispatchCo")
    admin = User.objects.create_user(
        email="ops@dispatch.com",
        password="Password123!",
        full_name="Ops Manager",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    customer = User.objects.create_user(
        email="cust@dispatch.com",
        password="Password123!",
        full_name="Cust",
        role=UserRole.CUSTOMER,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    now = timezone.now()
    # Invalid window end <= start rejected
    bad = client.post(
        "/api/deliveries/",
        {
            "recipient_name": "Invalid Window",
            "destination_address": "10 Main St",
            "scheduled_window_start": (now + timedelta(hours=4)).isoformat(),
            "scheduled_window_end": (now + timedelta(hours=2)).isoformat(),
        },
        format="json",
    )
    assert bad.status_code == 400

    created = client.post(
        "/api/deliveries/",
        {
            "recipient_name": "Beta Hub",
            "destination_address": "200 Commerce Blvd",
            "scheduled_window_start": (now + timedelta(hours=2)).isoformat(),
            "scheduled_window_end": (now + timedelta(hours=5)).isoformat(),
            "distance_km": 12.5,
            "estimated_cost": "35.00",
        },
        format="json",
    )
    assert created.status_code == 201
    del_id = created.data["id"]
    assert created.data["delivery_number"].startswith("DEL-")

    resched = client.post(
        f"/api/deliveries/{del_id}/reschedule/",
        {
            "scheduled_window_start": (now + timedelta(hours=6)).isoformat(),
            "scheduled_window_end": (now + timedelta(hours=9)).isoformat(),
        },
        format="json",
    )
    assert resched.status_code == 200

    client.force_authenticate(user=customer)
    denied = client.get("/api/deliveries/")
    assert denied.status_code == 403


@pytest.mark.django_db
def test_delivery_assignment_status_workflow_and_pod() -> None:
    org_a = Organization.objects.create(name="OrgAlpha")
    org_b = Organization.objects.create(name="OrgBeta")
    wh_mgr = User.objects.create_user(
        email="wh@alpha.com",
        password="Password123!",
        full_name="WH Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org_a,
    )
    agent1 = User.objects.create_user(
        email="a1@alpha.com",
        password="Password123!",
        full_name="Agent Alpha 1",
        role=UserRole.DELIVERY_AGENT,
        organization=org_a,
    )
    agent_other = User.objects.create_user(
        email="a2@beta.com",
        password="Password123!",
        full_name="Agent Beta",
        role=UserRole.DELIVERY_AGENT,
        organization=org_b,
    )

    now = timezone.now()
    delivery = Delivery.objects.create(
        organization=org_a,
        delivery_number="DEL-WF-1",
        recipient_name="Retail Store 5",
        destination_address="50 Market Ave",
        scheduled_window_start=now + timedelta(hours=1),
        scheduled_window_end=now + timedelta(hours=4),
        distance_km=9.0,
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)

    # Cross-org agent blocked
    cross = client.post(
        f"/api/deliveries/{delivery.id}/assign/",
        {"agent": str(agent_other.id), "vehicle_label": "VAN-9"},
        format="json",
    )
    assert cross.status_code == 400

    # Valid assignment
    assign_resp = client.post(
        f"/api/deliveries/{delivery.id}/assign/",
        {"agent": str(agent1.id), "vehicle_label": "VAN-1"},
        format="json",
    )
    assert assign_resp.status_code == 201

    # Switch to agent1: can list their assigned delivery and advance status
    client.force_authenticate(user=agent1)
    assert client.get("/api/deliveries/").data["count"] == 1
    assert client.post(
        f"/api/deliveries/{delivery.id}/update-status/",
        {"status": DeliveryStatus.PICKED_UP},
        format="json",
    ).status_code == 200
    assert client.post(
        f"/api/deliveries/{delivery.id}/update-status/",
        {"status": DeliveryStatus.IN_TRANSIT},
        format="json",
    ).status_code == 200

    # POD capture finalizes delivery
    pod_resp = client.post(
        f"/api/deliveries/{delivery.id}/proof-of-delivery/",
        {"recipient_name": "Store Lead", "signature_code": "OK-777"},
        format="json",
    )
    assert pod_resp.status_code == 201
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.DELIVERED
    assert delivery.actual_delivered_at is not None

    # Performance report and CSV export as WH manager
    client.force_authenticate(user=wh_mgr)
    report = client.get("/api/deliveries/performance-report/")
    assert report.status_code == 200
    assert report.data["total_deliveries"] == 1
    assert report.data["delivered_count"] == 1
    assert report.data["on_time_rate_pct"] == 100.0
    assert report.data["pod_compliance_pct"] == 100.0
    assert len(report.data["agent_leaderboard"]) == 1

    csv_resp = client.get("/api/deliveries/export-csv/")
    assert csv_resp.status_code == 200
    assert "DEL-WF-1" in csv_resp.content.decode()


@pytest.mark.django_db
def test_delivery_route_optimization_comparison_api() -> None:
    org = Organization.objects.create(name="RouteOps")
    admin = User.objects.create_user(
        email="route@routeops.com",
        password="Password123!",
        full_name="Dispatcher",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    resp = client.post(
        "/api/deliveries/optimize-route/",
        {
            "num_vehicles": 2,
            "vehicle_capacity": 40,
            "cost_per_km": 2.0,
            "waypoints": [
                {"id": "DEPOT", "name": "Hub", "lat": 30.2672, "lng": -97.7431, "demand_units": 0},
                {"id": "D1", "name": "Stop 1", "lat": 30.39, "lng": -97.72, "demand_units": 15},
                {"id": "D2", "name": "Stop 2", "lat": 30.28, "lng": -97.62, "demand_units": 20},
                {"id": "D3", "name": "Stop 3", "lat": 30.18, "lng": -97.79, "demand_units": 15},
            ],
        },
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["best_algorithm"] in {"shortest_path_2opt", "genetic_algorithm", "ortools_cvrp"}
    assert len(resp.data["solutions"]) == 3




