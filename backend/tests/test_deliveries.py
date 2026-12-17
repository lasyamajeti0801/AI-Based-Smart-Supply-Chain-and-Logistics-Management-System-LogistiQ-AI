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

