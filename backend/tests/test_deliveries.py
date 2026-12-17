"""Model and persistence tests for deliveries, assignments, and Proof of Delivery."""

from datetime import timedelta
from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from deliveries.models import Delivery, DeliveryAssignment, DeliveryStatus, ProofOfDelivery
from django.db import IntegrityError, transaction
from django.utils import timezone
from organizations.models import Organization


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
