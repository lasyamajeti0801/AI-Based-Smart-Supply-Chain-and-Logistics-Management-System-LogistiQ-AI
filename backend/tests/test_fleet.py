"""Tests for fleet vehicle, driver, maintenance, and fuel log models."""

from datetime import date
from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from fleet.models import Driver, FuelLog, MaintenanceRecord, Vehicle, VehicleStatus
from organizations.models import Organization
from rest_framework.test import APIClient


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


@pytest.mark.django_db
def test_fleet_registration_and_driver_assignment_api() -> None:
    org_a = Organization.objects.create(name="FleetAlpha")
    org_b = Organization.objects.create(name="FleetBeta")
    admin_a = User.objects.create_user(
        email="fleet@alpha.com",
        password="Password123!",
        full_name="Fleet Admin",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    customer = User.objects.create_user(
        email="cust@alpha.com",
        password="Password123!",
        full_name="Customer",
        role=UserRole.CUSTOMER,
        organization=org_a,
    )
    veh_b = Vehicle.objects.create(
        organization=org_b,
        registration_number="BETA-9",
        make_model="Sprinter",
    )

    client = APIClient()
    client.force_authenticate(user=admin_a)

    veh_resp = client.post(
        "/api/fleet/vehicles/",
        {"registration_number": "ALF-101", "make_model": "Freightliner", "capacity_kg": 4500.0},
        format="json",
    )
    assert veh_resp.status_code == 201
    veh_id = veh_resp.data["id"]

    drv_resp = client.post(
        "/api/fleet/drivers/",
        {"full_name": "Sam Hauler", "license_number": "TX-5521"},
        format="json",
    )
    assert drv_resp.status_code == 201
    drv_id = drv_resp.data["id"]

    # Cross-org vehicle assignment blocked
    cross = client.post(
        f"/api/fleet/drivers/{drv_id}/assign-vehicle/",
        {"vehicle_id": str(veh_b.id)},
        format="json",
    )
    assert cross.status_code == 404

    assigned = client.post(
        f"/api/fleet/drivers/{drv_id}/assign-vehicle/",
        {"vehicle_id": veh_id},
        format="json",
    )
    assert assigned.status_code == 200
    assert assigned.data["vehicle_registration"] == "ALF-101"

    client.force_authenticate(user=customer)
    assert client.get("/api/fleet/vehicles/").status_code == 403


@pytest.mark.django_db
def test_vehicle_maintenance_scheduling_and_status_sync() -> None:
    org = Organization.objects.create(name="MaintCo")
    admin = User.objects.create_user(
        email="maint@maintco.com",
        password="Password123!",
        full_name="Maint Lead",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    veh = Vehicle.objects.create(
        organization=org,
        registration_number="MNT-1",
        make_model="Isuzu NPR",
        odometer_km=68000.0,
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    created = client.post(
        "/api/fleet/maintenance/",
        {
            "vehicle": str(veh.id),
            "maintenance_type": "PREVENTIVE",
            "scheduled_date": "2026-05-01",
            "cost": "350.00",
            "odometer_at_service_km": 68000.0,
        },
        format="json",
    )
    assert created.status_code == 201
    rec_id = created.data["id"]

    assert len(client.get("/api/fleet/maintenance/upcoming/").data) == 1

    assert client.post(f"/api/fleet/maintenance/{rec_id}/start/").status_code == 200
    veh.refresh_from_db()
    assert veh.status == VehicleStatus.MAINTENANCE

    assert client.post(f"/api/fleet/maintenance/{rec_id}/complete/").status_code == 200
    veh.refresh_from_db()
    assert veh.status == VehicleStatus.AVAILABLE

    fuel_resp = client.post(
        "/api/fleet/fuel-logs/",
        {
            "vehicle": str(veh.id),
            "logged_date": "2026-05-02",
            "liters": 50.0,
            "total_cost": "100.00",
            "odometer_km": 68600.0,
            "distance_since_last_km": 600.0,
        },
        format="json",
    )
    assert fuel_resp.status_code == 201
    veh.refresh_from_db()
    assert veh.odometer_km == 68600.0

    analytics = client.get("/api/fleet/fuel-logs/cost-analytics/")
    assert analytics.status_code == 200
    assert analytics.data["total_fuel_cost"] == 100.0
    assert analytics.data["total_maintenance_cost"] == 350.0
    assert analytics.data["total_operational_cost"] == 450.0
    assert analytics.data["avg_km_per_liter"] == 12.0

    pred_resp = client.get("/api/fleet/vehicles/predictive-maintenance/")
    assert pred_resp.status_code == 200
    assert len(pred_resp.data["results"]) == 1
    assert "failure_probability" in pred_resp.data["results"][0]




