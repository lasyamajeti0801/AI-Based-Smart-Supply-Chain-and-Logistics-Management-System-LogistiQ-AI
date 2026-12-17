"""Tests for Supplier, SupplierContract, and SupplierScorecard models."""

from datetime import date, timedelta

import pytest
from accounts.models import User, UserRole
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.utils import timezone
from organizations.models import Organization
from rest_framework.test import APIClient
from suppliers.models import Supplier, SupplierContract, SupplierScorecard


@pytest.mark.django_db
def test_supplier_uniqueness_and_scorecard_calculation() -> None:
    org_a = Organization.objects.create(name="Org One")
    org_b = Organization.objects.create(name="Org Two")

    sup_a = Supplier.objects.create(
        organization=org_a,
        name="Pacific Components",
        code="SUP-001",
        contact_email="orders@pacific.test",
        lead_time_days=5,
    )
    # Same code allowed in a different tenant
    sup_b = Supplier.objects.create(
        organization=org_b,
        name="Pacific Components B",
        code="SUP-001",
        contact_email="orders@pacific-b.test",
    )
    assert sup_a.id != sup_b.id

    with pytest.raises(IntegrityError), transaction.atomic():
        Supplier.objects.create(
            organization=org_a,
            name="Duplicate Code",
            code="SUP-001",
            contact_email="dup@pacific.test",
        )

    contract = SupplierContract.objects.create(
        organization=org_a,
        supplier=sup_a,
        contract_number="CTR-2026-01",
        title="Annual Component Supply Agreement",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    assert contract.sla_on_time_target == 95.0

    scorecard = SupplierScorecard.objects.create(
        organization=org_a,
        supplier=sup_a,
        period_label="2026-Q1",
        on_time_delivery_rate=96.0,
        quality_acceptance_rate=98.0,
        fulfillment_rate=94.0,
        responsiveness_score=90.0,
    )
    # 0.35*96 + 0.30*98 + 0.25*94 + 0.10*90 = 33.6 + 29.4 + 23.5 + 9.0 = 95.5
    assert scorecard.composite_score == 95.5


@pytest.mark.django_db
def test_supplier_crud_registration_and_tenant_isolation() -> None:
    org_a = Organization.objects.create(name="Supplier Org A")
    org_b = Organization.objects.create(name="Supplier Org B")

    admin_a = User.objects.create_user(
        email="admin@supa.test",
        password="Password123!",
        full_name="Admin A",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    customer_a = User.objects.create_user(
        email="cust@supa.test",
        password="Password123!",
        full_name="Customer A",
        role=UserRole.CUSTOMER,
        organization=org_a,
    )
    admin_b = User.objects.create_user(
        email="admin@supb.test",
        password="Password123!",
        full_name="Admin B",
        role=UserRole.ORG_ADMIN,
        organization=org_b,
    )

    client = APIClient()
    client.force_authenticate(user=customer_a)
    assert client.get("/api/suppliers/").status_code == 403

    client.force_authenticate(user=admin_a)
    reg_resp = client.post(
        "/api/suppliers/register/",
        {
            "name": "Apex Raw Materials",
            "code": "apx-01",
            "contact_email": "sales@apex.test",
            "country": "Germany",
            "lead_time_days": 10,
        },
        format="json",
    )
    assert reg_resp.status_code == 201
    assert reg_resp.data["status"] == "PENDING"
    sup_id = reg_resp.data["id"]

    act_resp = client.post(f"/api/suppliers/{sup_id}/activate/")
    assert act_resp.status_code == 200
    assert act_resp.data["status"] == "ACTIVE"

    list_resp = client.get("/api/suppliers/?search=Apex")
    assert list_resp.status_code == 200
    assert list_resp.data["count"] == 1

    # Tenant B cannot access Tenant A supplier
    client.force_authenticate(user=admin_b)
    assert client.get(f"/api/suppliers/{sup_id}/").status_code == 404


@pytest.mark.django_db
def test_supplier_contracts_upload_validation_and_expiring(settings, tmp_path) -> None:
    settings.MEDIA_ROOT = tmp_path
    org = Organization.objects.create(name="Contract Org")
    admin = User.objects.create_user(
        email="contracts@org.test",
        password="Password123!",
        full_name="Contract Admin",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    supplier = Supplier.objects.create(
        organization=org,
        name="EuroFreight",
        code="EUF-01",
        contact_email="contracts@euro.test",
    )

    client = APIClient()
    client.force_authenticate(user=admin)

    bad_file = SimpleUploadedFile("malware.exe", b"MZ", content_type="application/octet-stream")
    bad_resp = client.post(
        "/api/suppliers/contracts/",
        {
            "supplier": str(supplier.id),
            "contract_number": "CTR-BAD",
            "title": "Invalid Extension",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "document": bad_file,
        },
        format="multipart",
    )
    assert bad_resp.status_code == 400

    today = timezone.now().date()
    good_file = SimpleUploadedFile("msa.pdf", b"%PDF-1.4 mock", content_type="application/pdf")
    good_resp = client.post(
        "/api/suppliers/contracts/",
        {
            "supplier": str(supplier.id),
            "contract_number": "CTR-GOOD",
            "title": "Master Supply Agreement",
            "start_date": str(today - timedelta(days=30)),
            "end_date": str(today + timedelta(days=10)),
            "document": good_file,
        },
        format="multipart",
    )
    assert good_resp.status_code == 201
    assert good_resp.data["uploaded_by"] == admin.id

    expiring_resp = client.get("/api/suppliers/contracts/expiring/")
    assert expiring_resp.status_code == 200
    assert len(expiring_resp.data) == 1
    assert expiring_resp.data[0]["contract_number"] == "CTR-GOOD"


@pytest.mark.django_db
def test_supplier_scorecard_api_updates_reliability_and_performance() -> None:
    org = Organization.objects.create(name="Scorecard Org")
    admin = User.objects.create_user(
        email="score@org.test",
        password="Password123!",
        full_name="Scorecard Admin",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    supplier = Supplier.objects.create(
        organization=org,
        name="Precision Steel",
        code="PRS-01",
        contact_email="qa@precision.test",
    )

    client = APIClient()
    client.force_authenticate(user=admin)

    sc1 = client.post(
        "/api/suppliers/scorecards/",
        {
            "supplier": str(supplier.id),
            "period_label": "2026-Q1",
            "on_time_delivery_rate": 80.0,
            "quality_acceptance_rate": 90.0,
            "fulfillment_rate": 85.0,
            "responsiveness_score": 85.0,
        },
        format="json",
    )
    assert sc1.status_code == 201
    # 0.35*80 + 0.30*90 + 0.25*85 + 0.10*85 = 28 + 27 + 21.25 + 8.5 = 84.75
    assert sc1.data["composite_score"] == 84.75

    sc2 = client.post(
        "/api/suppliers/scorecards/",
        {
            "supplier": str(supplier.id),
            "period_label": "2026-Q2",
            "on_time_delivery_rate": 100.0,
            "quality_acceptance_rate": 100.0,
            "fulfillment_rate": 100.0,
            "responsiveness_score": 100.0,
        },
        format="json",
    )
    assert sc2.status_code == 201

    perf_resp = client.get(f"/api/suppliers/{supplier.id}/performance/")
    assert perf_resp.status_code == 200
    assert perf_resp.data["average_composite_score"] == 92.38
    assert perf_resp.data["reliability_score"] == 92.38
