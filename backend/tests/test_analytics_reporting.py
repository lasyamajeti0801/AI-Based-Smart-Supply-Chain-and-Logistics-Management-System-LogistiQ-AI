"""Tests for centralized analytics, financial reporting, export formats, and AI assistant."""

from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from inventory.models import InventoryItem
from orders.models import Customer, SalesOrder
from organizations.models import Organization
from procurement.models import PurchaseOrder
from products.models import Product
from rest_framework.test import APIClient
from suppliers.models import Supplier
from warehouses.models import Warehouse


@pytest.mark.django_db
def test_centralized_business_analytics_overview_api() -> None:
    org = Organization.objects.create(name="ExecCorp")
    analyst = User.objects.create_user(
        email="exec@execcorp.com",
        password="Password123!",
        full_name="Analyst",
        role=UserRole.ANALYST,
        organization=org,
    )
    customer = User.objects.create_user(
        email="cust@execcorp.com",
        password="Password123!",
        full_name="Customer",
        role=UserRole.CUSTOMER,
        organization=org,
    )

    sup = Supplier.objects.create(
        organization=org,
        name="TopSup",
        code="TS-1",
        contact_email="ts@sup.com",
        reliability_score=94.0,
    )
    prod = Product.objects.create(
        organization=org,
        preferred_supplier=sup,
        sku="EXEC-1",
        name="Control Unit",
        unit_cost=Decimal("100.00"),
        selling_price=Decimal("180.00"),
    )
    Warehouse.objects.create(
        organization=org,
        name="Main DC",
        code="MAIN",
        capacity=1000,
        occupied_units=450,
    )
    InventoryItem.objects.create(
        organization=org,
        product=prod,
        warehouse_code="MAIN",
        quantity=10,
        reorder_level=20,
    )
    PurchaseOrder.objects.create(
        organization=org,
        supplier=sup,
        po_number="PO-EX-1",
        total_amount=Decimal("2500.00"),
    )
    cust = Customer.objects.create(
        organization=org,
        name="ClientCo",
        code="CL-1",
        email="cl@client.com",
    )
    SalesOrder.objects.create(
        organization=org,
        customer=cust,
        order_number="SO-EX-1",
        total_amount=Decimal("5400.00"),
    )

    client = APIClient()
    client.force_authenticate(user=analyst)

    resp = client.get("/api/analytics/overview/")
    assert resp.status_code == 200
    assert resp.data["orders"]["gross_revenue"] == 5400.0
    assert resp.data["procurement"]["committed_spend"] == 2500.0
    assert resp.data["inventory"]["low_stock_count"] == 1
    assert resp.data["warehouses"]["utilization_pct"] == 45.0

    client.force_authenticate(user=customer)
    assert client.get("/api/analytics/overview/").status_code == 403

    client.force_authenticate(user=analyst)
    fin = client.get("/api/analytics/financials/")
    assert fin.status_code == 200
    assert fin.data["gross_revenue"] == 5400.0
    assert fin.data["expenditure_breakdown"]["procurement"] == 2500.0
    assert fin.data["net_operating_margin"] == 2900.0
    assert len(fin.data["monthly_trend"]) == 1

    # PDF, Excel, CSV exports
    pdf_resp = client.get("/api/analytics/export-report/?file_format=pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    xlsx_resp = client.get("/api/analytics/export-report/?file_format=xlsx")
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"

    csv_resp = client.get("/api/analytics/export-report/?file_format=csv")
    assert csv_resp.status_code == 200
    assert "Gross Revenue" in csv_resp.content.decode()

    rec_resp = client.get("/api/analytics/recommendations/?q=inventory")
    assert rec_resp.status_code == 200
    assert rec_resp.data["count"] >= 1
    assert any(r["domain"] == "inventory" for r in rec_resp.data["recommendations"])



