"""Tests for Warehouse, StorageLocation, BinAllocation, and PickingTask models."""

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from organizations.models import Organization
from products.models import Product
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


@pytest.mark.django_db
def test_bin_and_shelf_allocation_updates_load_and_blocks_overflow() -> None:
    org = Organization.objects.create(name="Bin Alloc Org")
    mgr = User.objects.create_user(
        email="bin@alloc.test",
        password="Password123!",
        full_name="Bin Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    wh = Warehouse.objects.create(organization=org, name="Bin Hub", code="BH", capacity=100)
    loc = StorageLocation.objects.create(
        organization=org, warehouse=wh, bin_code="A-01-01", max_capacity=50
    )
    prod = Product.objects.create(organization=org, sku="BIN-SKU-1", name="Crate")

    client = APIClient()
    client.force_authenticate(user=mgr)

    alloc_ok = client.post(
        "/api/warehouses/allocations/allocate/",
        {"location_id": str(loc.id), "product_id": str(prod.id), "quantity": 35},
        format="json",
    )
    assert alloc_ok.status_code == 200
    assert alloc_ok.data["quantity"] == 35

    loc.refresh_from_db()
    wh.refresh_from_db()
    assert loc.current_load == 35
    assert wh.occupied_units == 35

    # Overflow bin max_capacity (35 + 20 > 50)
    alloc_bad = client.post(
        "/api/warehouses/allocations/allocate/",
        {"location_id": str(loc.id), "product_id": str(prod.id), "quantity": 20},
        format="json",
    )
    assert alloc_bad.status_code == 400

    rel_ok = client.post(
        "/api/warehouses/allocations/release/",
        {"location_id": str(loc.id), "product_id": str(prod.id), "quantity": 15},
        format="json",
    )
    assert rel_ok.status_code == 200
    assert rel_ok.data["quantity"] == 20
    wh.refresh_from_db()
    assert wh.occupied_units == 20


@pytest.mark.django_db
def test_picking_and_packing_state_transitions() -> None:
    org = Organization.objects.create(name="Pick Pack Org")
    mgr = User.objects.create_user(
        email="pick@pack.test",
        password="Password123!",
        full_name="Pick Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    wh = Warehouse.objects.create(organization=org, name="Fulfillment Hub", code="FH-1")
    client = APIClient()
    client.force_authenticate(user=mgr)

    create_resp = client.post(
        "/api/warehouses/picking-tasks/",
        {
            "warehouse": str(wh.id),
            "order_reference": "SO-9001",
            "items": [{"sku": "SKU-1", "qty": 5}],
        },
        format="json",
    )
    assert create_resp.status_code == 201
    task_id = create_resp.data["id"]
    assert create_resp.data["status"] == "PENDING"

    # Cannot complete before picking & packing
    bad_complete = client.post(f"/api/warehouses/picking-tasks/{task_id}/complete/")
    assert bad_complete.status_code == 400

    assert client.post(f"/api/warehouses/picking-tasks/{task_id}/start-picking/").data["status"] == "PICKING"
    pack_resp = client.post(
        f"/api/warehouses/picking-tasks/{task_id}/pack/",
        {"packing_notes": "Palletized & shrink-wrapped"},
        format="json",
    )
    assert pack_resp.status_code == 200
    assert pack_resp.data["status"] == "PACKED"

    done_resp = client.post(f"/api/warehouses/picking-tasks/{task_id}/complete/")
    assert done_resp.status_code == 200
    assert done_resp.data["status"] == "COMPLETED"
    assert done_resp.data["completed_at"] is not None


@pytest.mark.django_db
def test_warehouse_utilization_analytics_endpoint() -> None:
    org = Organization.objects.create(name="Util Org")
    mgr = User.objects.create_user(
        email="util@wh.test",
        password="Password123!",
        full_name="Util Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    wh = Warehouse.objects.create(
        organization=org, name="North Hub", code="NH-1", capacity=1000, occupied_units=400
    )
    StorageLocation.objects.create(
        organization=org, warehouse=wh, zone="A", bin_code="A-01", max_capacity=500, current_load=400
    )

    client = APIClient()
    client.force_authenticate(user=mgr)
    resp = client.get("/api/warehouses/utilization/")
    assert resp.status_code == 200
    assert resp.data["summary"]["overall_utilization_pct"] == 40.0
    assert resp.data["facilities"][0]["zones"][0]["zone"] == "A"
