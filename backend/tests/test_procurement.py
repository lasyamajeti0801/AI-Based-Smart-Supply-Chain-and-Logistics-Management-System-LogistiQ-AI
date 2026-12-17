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
