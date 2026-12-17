"""Tests for InventoryItem and StockMovement models and DB constraints."""

import pytest
from django.db import IntegrityError, transaction
from inventory.models import InventoryItem, MovementType, StockMovement
from organizations.models import Organization
from products.models import Product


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
