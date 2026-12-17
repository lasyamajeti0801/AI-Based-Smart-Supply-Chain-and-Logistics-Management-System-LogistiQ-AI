"""Tests for fleet vehicle, driver, maintenance, and fuel log models."""

from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from fleet.models import Driver, FuelLog, MaintenanceRecord, Vehicle, VehicleStatus
from organizations.models import Organization


@pytest.mark.django_db
def test_fleet_models_constraints_and_relations() -> None:
    org = Organization.objects.create(name="FleetOrg")
    veh = Vehicle.objects.create(
        organization=org,
        registration_number="TX-1042",
        make_model="Ford E-Transit",
        capacity_kg=1800.0,
        odometer_km=42500.0,
    )
    assert veh.status == VehicleStatus.AVAILABLE

    with pytest.raises(IntegrityError), transaction.atomic():
        Vehicle.objects.create(
            organization=org,
            registration_number="TX-1042",
            make_model="Duplicate",
        )

    driver = Driver.objects.create(
        organization=org,
        full_name="Jordan Mile",
        license_number="DL-9981",
        assigned_vehicle=veh,
    )
    assert driver.assigned_vehicle == veh

    maint = MaintenanceRecord.objects.create(
        organization=org,
        vehicle=veh,
        scheduled_date=date(2026, 4, 15),
        cost=Decimal("240.00"),
    )
    fuel = FuelLog.objects.create(
        organization=org,
        vehicle=veh,
        logged_date=date(2026, 4, 10),
        liters=55.0,
        total_cost=Decimal("82.50"),
        odometer_km=42500.0,
        distance_since_last_km=480.0,
    )
    assert maint.vehicle == veh
    assert fuel.liters == 55.0
