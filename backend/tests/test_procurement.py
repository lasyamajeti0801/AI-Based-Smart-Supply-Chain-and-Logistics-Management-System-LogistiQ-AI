"""Tests for PurchaseOrder models, nested line creation, and RBAC."""

import pytest
from accounts.models import User, UserRole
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
