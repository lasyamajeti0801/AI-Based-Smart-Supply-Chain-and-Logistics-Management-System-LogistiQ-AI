"""Tests for Supplier, SupplierContract, and SupplierScorecard models."""

from datetime import date

import pytest
from django.db import IntegrityError, transaction
from organizations.models import Organization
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
