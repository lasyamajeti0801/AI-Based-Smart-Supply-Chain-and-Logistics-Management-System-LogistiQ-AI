"""Tests for shipment tracking models, APIs, WebSocket updates, and ETA prediction."""

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from organizations.models import Organization
from shipments.models import Shipment, ShipmentEvent, ShipmentStatus


@pytest.mark.django_db
def test_shipment_and_event_models() -> None:
    org = Organization.objects.create(name="TrackShip")
    now = timezone.now()
    ship = Shipment.objects.create(
        organization=org,
        tracking_number="TRK-1001",
        origin_name="Austin Hub",
        destination_name="Dallas DC",
        total_distance_km=310.0,
        remaining_distance_km=310.0,
        scheduled_eta=now + timedelta(hours=6),
    )
    assert ship.status == ShipmentStatus.PENDING

    with pytest.raises(IntegrityError), transaction.atomic():
        Shipment.objects.create(
            organization=org,
            tracking_number="TRK-1001",
            origin_name="Dup",
            destination_name="Dup",
            scheduled_eta=now + timedelta(hours=2),
        )

    evt = ShipmentEvent.objects.create(
        organization=org,
        shipment=ship,
        event_type="DEPARTED_HUB",
        location_name="Austin I-35",
        latitude=30.35,
        longitude=-97.70,
        status_after=ShipmentStatus.IN_TRANSIT,
    )
    assert evt.shipment == ship
