"""API tests for supplier risk classification, Isolation Forest anomalies, and SHAP."""

from datetime import date
from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from organizations.models import Organization
from procurement.models import InvoiceMatchStatus, PurchaseOrder, SupplierInvoice
from rest_framework.test import APIClient
from suppliers.models import Supplier, SupplierScorecard


@pytest.mark.django_db
def test_supplier_risk_analysis_and_shap_api() -> None:
    org = Organization.objects.create(name="RiskOrg")
    analyst = User.objects.create_user(
        email="risk@riskorg.com",
        password="Password123!",
        full_name="Risk Analyst",
        role=UserRole.ANALYST,
        organization=org,
    )
    Supplier.objects.create(
        organization=org,
        name="Alpha Reliable",
        code="AR-1",
        contact_email="alpha@sup.com",
        lead_time_days=4,
        reliability_score=96.0,
    )
    risky_sup = Supplier.objects.create(
        organization=org,
        name="Omega Delayed",
        code="OD-2",
        contact_email="omega@sup.com",
        lead_time_days=19,
        reliability_score=58.0,
    )
    SupplierScorecard.objects.create(
        organization=org,
        supplier=risky_sup,
        period_label="2026-Q1",
        on_time_delivery_rate=55.0,
        quality_acceptance_rate=62.0,
        fulfillment_rate=60.0,
    )
    po = PurchaseOrder.objects.create(
        organization=org,
        supplier=risky_sup,
        po_number="PO-RISK-1",
        total_amount=Decimal("1000.00"),
    )
    SupplierInvoice.objects.create(
        organization=org,
        purchase_order=po,
        invoice_number="INV-SPIKE-1",
        invoice_amount=Decimal("1400.00"),
        matched_amount=Decimal("1000.00"),
        variance_amount=Decimal("400.00"),
        match_status=InvoiceMatchStatus.DISCREPANCY,
        issued_date=date(2026, 3, 10),
    )

    client = APIClient()
    client.force_authenticate(user=analyst)

    resp = client.get("/api/suppliers/risk-analysis/")
    assert resp.status_code == 200
    assert resp.data["evaluation_metrics"]["roc_auc"] > 0.8
    assert len(resp.data["suppliers"]) == 2
    by_name = {s["supplier_name"]: s for s in resp.data["suppliers"]}
    assert by_name["Omega Delayed"]["high_risk_probability"] > by_name["Alpha Reliable"]["high_risk_probability"]
    assert len(by_name["Omega Delayed"]["attributions"]) > 0
    assert any(a["transaction_id"] == "INV-SPIKE-1" and a["is_anomaly"] for a in resp.data["anomalies"])
