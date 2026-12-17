"""Tests for PurchaseOrder models, nested line creation, and RBAC."""

import pytest
from accounts.models import User, UserRole
from inventory.models import InventoryItem
from organizations.models import Organization
from products.models import Product
from rest_framework.test import APIClient
from suppliers.models import Supplier
from warehouses.models import Warehouse


@pytest.mark.django_db
def test_purchase_order_creation_and_total_calculation() -> None:
    org = Organization.objects.create(name="Procurement Org")
    inv_mgr = User.objects.create_user(
        email="buyer@proc.test",
        password="Password123!",
        full_name="Procurement Buyer",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    supplier = Supplier.objects.create(
        organization=org, name="Global Chips", code="GC-01", contact_email="sales@gc.test"
    )
    wh = Warehouse.objects.create(organization=org, name="Main DC", code="MDC")
    p1 = Product.objects.create(organization=org, sku="CHIP-1", name="Controller IC")
    p2 = Product.objects.create(organization=org, sku="CHIP-2", name="Voltage Regulator")

    client = APIClient()
    client.force_authenticate(user=inv_mgr)

    resp = client.post(
        "/api/procurement/purchase-orders/",
        {
            "po_number": "PO-2026-001",
            "supplier": str(supplier.id),
            "warehouse": str(wh.id),
            "items": [
                {"product": str(p1.id), "quantity_ordered": 10, "unit_cost": "12.50"},
                {"product": str(p2.id), "quantity_ordered": 20, "unit_cost": "3.25"},
            ],
        },
        format="json",
    )
    assert resp.status_code == 201
    # 10*12.50 + 20*3.25 = 125.00 + 65.00 = 190.00
    assert resp.data["total_amount"] == "190.00"
    assert len(resp.data["items"]) == 2
    assert resp.data["status"] == "DRAFT"


@pytest.mark.django_db
def test_purchase_order_approval_workflow_and_rbac() -> None:
    org = Organization.objects.create(name="Approval Org")
    buyer = User.objects.create_user(
        email="buyer@app.test",
        password="Password123!",
        full_name="Buyer",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    approver = User.objects.create_user(
        email="admin@app.test",
        password="Password123!",
        full_name="Org Approver",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    supplier = Supplier.objects.create(
        organization=org, name="Reliable Parts", code="RP-1", contact_email="rp@parts.test"
    )
    prod = Product.objects.create(organization=org, sku="RP-10", name="Gasket")

    client = APIClient()
    client.force_authenticate(user=buyer)
    po = client.post(
        "/api/procurement/purchase-orders/",
        {
            "po_number": "PO-APP-01",
            "supplier": str(supplier.id),
            "items": [{"product": str(prod.id), "quantity_ordered": 5, "unit_cost": "10.00"}],
        },
        format="json",
    ).data
    po_id = po["id"]

    sub = client.post(f"/api/procurement/purchase-orders/{po_id}/submit/")
    assert sub.status_code == 200
    assert sub.data["status"] == "PENDING_APPROVAL"

    # Buyer lacks procurement:approve capability
    assert client.post(f"/api/procurement/purchase-orders/{po_id}/approve/").status_code == 403

    client.force_authenticate(user=approver)
    app_resp = client.post(f"/api/procurement/purchase-orders/{po_id}/approve/")
    assert app_resp.status_code == 200
    assert app_resp.data["status"] == "APPROVED"
    assert app_resp.data["approved_by"] == approver.id

    # Second PO rejection requires reason
    client.force_authenticate(user=buyer)
    po2_id = client.post(
        "/api/procurement/purchase-orders/",
        {
            "po_number": "PO-APP-02",
            "supplier": str(supplier.id),
            "items": [{"product": str(prod.id), "quantity_ordered": 2, "unit_cost": "10.00"}],
        },
        format="json",
    ).data["id"]
    client.post(f"/api/procurement/purchase-orders/{po2_id}/submit/")

    client.force_authenticate(user=approver)
    assert client.post(f"/api/procurement/purchase-orders/{po2_id}/reject/", {}, format="json").status_code == 400
    rej = client.post(
        f"/api/procurement/purchase-orders/{po2_id}/reject/",
        {"reason": "Exceeds quarterly budget"},
        format="json",
    )
    assert rej.status_code == 200
    assert rej.data["status"] == "REJECTED"
    assert rej.data["rejection_reason"] == "Exceeds quarterly budget"


@pytest.mark.django_db
def test_goods_receipt_stocks_inventory_and_matches_invoice() -> None:
    org = Organization.objects.create(name="GRN Match Org")
    admin = User.objects.create_user(
        email="admin@grn.test",
        password="Password123!",
        full_name="Org Admin",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    supplier = Supplier.objects.create(
        organization=org, name="Precision Parts", code="PP-1", contact_email="pp@parts.test"
    )
    wh = Warehouse.objects.create(organization=org, name="GRN Hub", code="GRN-WH")
    prod = Product.objects.create(organization=org, sku="GRN-SKU", name="Valve Seal")

    client = APIClient()
    client.force_authenticate(user=admin)

    po = client.post(
        "/api/procurement/purchase-orders/",
        {
            "po_number": "PO-GRN-01",
            "supplier": str(supplier.id),
            "warehouse": str(wh.id),
            "items": [{"product": str(prod.id), "quantity_ordered": 10, "unit_cost": "15.00"}],
        },
        format="json",
    ).data
    po_id = po["id"]
    item_id = po["items"][0]["id"]

    client.post(f"/api/procurement/purchase-orders/{po_id}/submit/")
    client.post(f"/api/procurement/purchase-orders/{po_id}/approve/")

    # Partial receipt of 6 units => stocks 6 units into GRN-WH
    grn1 = client.post(
        f"/api/procurement/purchase-orders/{po_id}/receive/",
        {
            "receipt_number": "GRN-001",
            "lines": [{"item_id": item_id, "quantity": 6}],
        },
        format="json",
    )
    assert grn1.status_code == 201
    assert client.get(f"/api/procurement/purchase-orders/{po_id}/").data["status"] == "PARTIALLY_RECEIVED"
    inv = InventoryItem.objects.get(organization=org, product=prod, warehouse_code="GRN-WH")
    assert inv.quantity == 6

    # Discrepancy invoice for $150 when only $90 (6 * $15) received
    inv_bad = client.post(
        "/api/procurement/invoices/",
        {
            "purchase_order": po_id,
            "invoice_number": "INV-100",
            "invoice_amount": "150.00",
            "issued_date": "2026-12-01",
        },
        format="json",
    )
    assert inv_bad.status_code == 201
    assert inv_bad.data["match_status"] == "DISCREPANCY"
    assert inv_bad.data["variance_amount"] == "60.00"

    # Receive remaining 4 units => PO status RECEIVED, inventory=10, new invoice $150 MATCHED
    grn2 = client.post(
        f"/api/procurement/purchase-orders/{po_id}/receive/",
        {
            "receipt_number": "GRN-002",
            "lines": [{"item_id": item_id, "quantity": 4}],
        },
        format="json",
    )
    assert grn2.status_code == 201
    assert client.get(f"/api/procurement/purchase-orders/{po_id}/").data["status"] == "RECEIVED"
    inv.refresh_from_db()
    assert inv.quantity == 10

    inv_ok = client.post(
        "/api/procurement/invoices/",
        {
            "purchase_order": po_id,
            "invoice_number": "INV-101",
            "invoice_amount": "150.00",
            "issued_date": "2026-12-02",
        },
        format="json",
    )
    assert inv_ok.status_code == 201
    assert inv_ok.data["match_status"] == "MATCHED"


@pytest.mark.django_db
def test_procurement_summary_report_csv_and_tenant_isolation() -> None:
    org_a = Organization.objects.create(name="Proc Report A")
    org_b = Organization.objects.create(name="Proc Report B")
    admin_a = User.objects.create_user(
        email="rep@proca.test",
        password="Password123!",
        full_name="Proc A",
        role=UserRole.ORG_ADMIN,
        organization=org_a,
    )
    admin_b = User.objects.create_user(
        email="rep@procb.test",
        password="Password123!",
        full_name="Proc B",
        role=UserRole.ORG_ADMIN,
        organization=org_b,
    )
    sup_a = Supplier.objects.create(
        organization=org_a, name="Alpha Mfg", code="AM-1", contact_email="am@test.io"
    )
    prod_a = Product.objects.create(organization=org_a, sku="REP-1", name="Bearing Set")

    client = APIClient()
    client.force_authenticate(user=admin_a)
    po = client.post(
        "/api/procurement/purchase-orders/",
        {
            "po_number": "PO-REP-01",
            "supplier": str(sup_a.id),
            "items": [{"product": str(prod_a.id), "quantity_ordered": 8, "unit_cost": "25.00"}],
        },
        format="json",
    ).data

    summary = client.get("/api/procurement/purchase-orders/summary/")
    assert summary.status_code == 200
    assert summary.data["total_orders"] == 1
    assert summary.data["total_spend"] == "200.00"

    csv_resp = client.get("/api/procurement/purchase-orders/export-csv/")
    assert csv_resp.status_code == 200
    assert b"PO-REP-01" in csv_resp.content

    # Tenant B cannot see Tenant A POs or summary
    client.force_authenticate(user=admin_b)
    assert client.get(f"/api/procurement/purchase-orders/{po['id']}/").status_code == 404
    assert client.get("/api/procurement/purchase-orders/summary/").data["total_orders"] == 0
