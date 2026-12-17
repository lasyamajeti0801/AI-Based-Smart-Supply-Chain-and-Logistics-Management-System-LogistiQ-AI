"""Tests for Warehouse, StorageLocation, BinAllocation, and PickingTask models."""

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from organizations.models import Organization
from rest_framework.test import APIClient
from warehouses.models import StorageLocation, Warehouse


@pytest.mark.django_db
def test_warehouse_and_storage_location_capacity_constraints() -> None:
    org = Organization.objects.create(name="Warehouse Model Org")
    wh = Warehouse.objects.create(
        organization=org,
        name="Central Hub",
        code="WH-CENTRAL",
        capacity=1000,
        occupied_units=250,
    )
    assert wh.utilization_pct == 25.0

    loc = StorageLocation.objects.create(
        organization=org,
        warehouse=wh,
        zone="A",
        aisle="01",
        rack="02",
        shelf="03",
        bin_code="A-01-02-03",
        max_capacity=200,
        current_load=50,
    )
    assert str(loc) == "WH-CENTRAL:A-01-02-03"

    with pytest.raises(IntegrityError), transaction.atomic():
        Warehouse.objects.create(
            organization=org,
            name="Overflow Hub",
            code="WH-OVER",
            capacity=100,
            occupied_units=150,
        )


@pytest.mark.django_db
def test_warehouse_capacity_and_location_api() -> None:
    org = Organization.objects.create(name="Capacity Org")
    mgr = User.objects.create_user(
        email="whmgr@cap.test",
        password="Password123!",
        full_name="WH Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=mgr)

    wh_resp = client.post(
        "/api/warehouses/",
        {"name": "West Coast DC", "code": "wcdc", "city": "Oakland", "capacity": 500},
        format="json",
    )
    assert wh_resp.status_code == 201
    wh_id = wh_resp.data["id"]
    assert wh_resp.data["code"] == "WCDC"

    cap_ok = client.patch(
        f"/api/warehouses/{wh_id}/capacity/",
        {"capacity": 600, "occupied_units": 300},
        format="json",
    )
    assert cap_ok.status_code == 200
    assert cap_ok.data["utilization_pct"] == 50.0
    assert cap_ok.data["available_capacity"] == 300

    cap_bad = client.patch(
        f"/api/warehouses/{wh_id}/capacity/",
        {"occupied_units": 700},
        format="json",
    )
    assert cap_bad.status_code == 400

    loc_resp = client.post(
        "/api/warehouses/locations/",
        {
            "warehouse": wh_id,
            "zone": "B",
            "aisle": "03",
            "rack": "01",
            "shelf": "02",
            "bin_code": "B-03-01-02",
            "max_capacity": 120,
        },
        format="json",
    )
    assert loc_resp.status_code == 201
    assert loc_resp.data["warehouse_code"] == "WCDC"
