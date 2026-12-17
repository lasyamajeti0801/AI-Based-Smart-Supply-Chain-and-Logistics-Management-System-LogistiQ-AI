"""Tests for InventoryItem and StockMovement models and DB constraints."""

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from inventory.models import InventoryItem, MovementType, StockMovement
from organizations.models import Organization
from products.models import Product
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_inventory_constraints_and_ledger() -> None:
    org = Organization.objects.create(name="Inventory Model Org")
    product = Product.objects.create(organization=org, sku="INV-SKU-1", name="Hydraulic Valve")

    item = InventoryItem.objects.create(
        organization=org,
        product=product,
        warehouse_code="WH-NORTH",
        quantity=100,
        reserved_quantity=25,
        reorder_level=30,
    )
    assert item.available_quantity == 75
    assert item.is_low_stock is False

    movement = StockMovement.objects.create(
        organization=org,
        inventory_item=item,
        movement_type=MovementType.STOCK_IN,
        quantity_delta=100,
        previous_quantity=0,
        new_quantity=100,
        reference_code="INIT-001",
    )
    assert movement.new_quantity == 100

    # Reserved quantity cannot exceed quantity on hand
    with pytest.raises(IntegrityError), transaction.atomic():
        InventoryItem.objects.create(
            organization=org,
            product=product,
            warehouse_code="WH-SOUTH",
            quantity=10,
            reserved_quantity=15,
        )


@pytest.mark.django_db
def test_stock_in_and_stock_out_operations() -> None:
    org = Organization.objects.create(name="Stock Ops Org")
    mgr = User.objects.create_user(
        email="ops@stock.test",
        password="Password123!",
        full_name="Ops Manager",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    product = Product.objects.create(organization=org, sku="OPS-100", name="Steel Bearing")

    client = APIClient()
    client.force_authenticate(user=mgr)

    in_resp = client.post(
        "/api/inventory/stock-in/",
        {
            "product_id": str(product.id),
            "warehouse_code": "wh-east",
            "quantity": 60,
            "reference_code": "PO-1001",
        },
        format="json",
    )
    assert in_resp.status_code == 200
    assert in_resp.data["inventory_item"]["quantity"] == 60
    assert in_resp.data["inventory_item"]["warehouse_code"] == "WH-EAST"

    out_resp = client.post(
        "/api/inventory/stock-out/",
        {
            "product_id": str(product.id),
            "warehouse_code": "WH-EAST",
            "quantity": 25,
            "reference_code": "SO-5001",
        },
        format="json",
    )
    assert out_resp.status_code == 200
    assert out_resp.data["inventory_item"]["quantity"] == 35

    # Exceeding available stock fails cleanly
    bad_out = client.post(
        "/api/inventory/stock-out/",
        {"product_id": str(product.id), "warehouse_code": "WH-EAST", "quantity": 50},
        format="json",
    )
    assert bad_out.status_code == 400

    movements = client.get("/api/inventory/movements/")
    assert movements.status_code == 200
    assert movements.data["count"] == 2
