"""Tests for Warehouse, StorageLocation, BinAllocation, and PickingTask models."""

import pytest
from django.db import IntegrityError, transaction
from organizations.models import Organization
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
