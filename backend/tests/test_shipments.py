"""Tests for shipment tracking models, APIs, WebSocket updates, and ETA prediction."""

import asyncio
from datetime import timedelta

import pytest
from accounts.models import User, UserRole
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from config.asgi import application
from django.db import IntegrityError, transaction
from django.utils import timezone
from organizations.models import Organization
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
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


@pytest.mark.django_db
def test_shipment_event_management_api() -> None:
    org = Organization.objects.create(name="TransitOrg")
    admin = User.objects.create_user(
        email="ops@transit.com",
        password="Password123!",
        full_name="Ops",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    now = timezone.now()
    created = client.post(
        "/api/shipments/",
        {
            "origin_name": "Austin Warehouse",
            "origin_lat": 30.2672,
            "origin_lng": -97.7431,
            "destination_name": "Dallas DC",
            "destination_lat": 32.7767,
            "destination_lng": -96.7970,
            "scheduled_eta": (now + timedelta(hours=5)).isoformat(),
        },
        format="json",
    )
    assert created.status_code == 201
    ship_id = created.data["id"]
    trk = created.data["tracking_number"]
    assert trk.startswith("TRK-")
    assert created.data["total_distance_km"] > 280.0

    # Record midpoint checkpoint (Waco, TX)
    evt_resp = client.post(
        f"/api/shipments/{ship_id}/record-event/",
        {
            "event_type": "CHECKPOINT",
            "location_name": "Waco I-35",
            "latitude": 31.5493,
            "longitude": -97.1467,
            "status_after": ShipmentStatus.IN_TRANSIT,
        },
        format="json",
    )
    assert evt_resp.status_code == 201
    assert evt_resp.data["shipment"]["remaining_distance_km"] < created.data["total_distance_km"]

    # Lookup by tracking number
    lookup = client.get(f"/api/shipments/track/{trk}/")
    assert lookup.status_code == 200
    assert len(lookup.data["events"]) == 1


@pytest.mark.django_db(transaction=True)
def test_websocket_shipment_tracking_stream() -> None:
    org = Organization.objects.create(name="LiveSocketOrg")
    other_org = Organization.objects.create(name="OtherSocketOrg")
    user = User.objects.create_user(
        email="ws@live.com",
        password="Password123!",
        full_name="Live Ops",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    intruder = User.objects.create_user(
        email="intruder@other.com",
        password="Password123!",
        full_name="Intruder",
        role=UserRole.ORG_ADMIN,
        organization=other_org,
    )
    Shipment.objects.create(
        organization=org,
        tracking_number="TRK-WS-99",
        origin_name="Hub A",
        destination_name="Hub B",
        scheduled_eta=timezone.now() + timedelta(hours=3),
    )

    token_ok = str(AccessToken.for_user(user))
    token_bad = str(AccessToken.for_user(intruder))

    async def _run_ws_checks() -> None:
        # Cross-org rejected
        bad_comm = WebsocketCommunicator(
            application, f"/ws/shipments/TRK-WS-99/?token={token_bad}"
        )
        connected_bad, _ = await bad_comm.connect()
        assert connected_bad is False

        # Authorized tenant connects & receives broadcast
        comm = WebsocketCommunicator(
            application, f"/ws/shipments/TRK-WS-99/?token={token_ok}"
        )
        connected, _ = await comm.connect()
        assert connected is True

        channel_layer = get_channel_layer()
        await channel_layer.group_send(
            "shipment_TRK-WS-99",
            {
                "type": "shipment.update",
                "payload": {
                    "tracking_number": "TRK-WS-99",
                    "status": ShipmentStatus.IN_TRANSIT,
                    "location_name": "Checkpoint 1",
                },
            },
        )
        msg = await comm.receive_json_from()
        assert msg["tracking_number"] == "TRK-WS-99"
        assert msg["status"] == ShipmentStatus.IN_TRANSIT
        await comm.disconnect()

    asyncio.run(_run_ws_checks())


@pytest.mark.django_db
def test_shipment_eta_and_delay_prediction_api() -> None:
    org = Organization.objects.create(name="EtaOrg")
    admin = User.objects.create_user(
        email="eta@etaorg.com",
        password="Password123!",
        full_name="Ops Lead",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    ship = Shipment.objects.create(
        organization=org,
        tracking_number="TRK-ETA-1",
        origin_name="Austin",
        destination_name="Houston",
        total_distance_km=260.0,
        remaining_distance_km=220.0,
        average_speed_kmh=55.0,
        scheduled_eta=timezone.now() + timedelta(hours=3),
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    # Normal speed -> 220/55 = 4h vs 3h left -> ~60m delay -> DELAYED
    resp = client.get(f"/api/shipments/{ship.id}/eta-prediction/?traffic_factor=1.2")
    assert resp.status_code == 200
    assert resp.data["delay_risk_tier"] == "DELAYED"
    assert resp.data["delay_minutes"] > 30
    assert resp.data["delay_probability"] > 0.6



