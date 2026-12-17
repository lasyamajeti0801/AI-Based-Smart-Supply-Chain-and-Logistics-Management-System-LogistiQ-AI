"""Tests for InventoryItem and StockMovement models and DB constraints."""

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from django.db.models import Sum
from inventory.models import InventoryItem, MovementType, StockMovement
from inventory.services import (
    InsufficientStockError,
    adjust_stock,
    record_stock_in,
    record_stock_out,
    transfer_stock,
)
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


@pytest.mark.django_db
def test_inventory_transfer_and_adjustment_workflows() -> None:
    org = Organization.objects.create(name="Transfer Org")
    mgr = User.objects.create_user(
        email="xfer@stock.test",
        password="Password123!",
        full_name="Transfer Manager",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    product = Product.objects.create(organization=org, sku="XFER-1", name="Sensor Module")
    client = APIClient()
    client.force_authenticate(user=mgr)

    client.post(
        "/api/inventory/stock-in/",
        {"product_id": str(product.id), "warehouse_code": "WH-A", "quantity": 100},
        format="json",
    )

    xfer_resp = client.post(
        "/api/inventory/transfer/",
        {
            "product_id": str(product.id),
            "source_warehouse": "WH-A",
            "target_warehouse": "WH-B",
            "quantity": 40,
            "reference_code": "TRF-01",
        },
        format="json",
    )
    assert xfer_resp.status_code == 200
    assert xfer_resp.data["source"]["quantity"] == 60
    assert xfer_resp.data["target"]["quantity"] == 40

    # Same warehouse transfer rejected
    bad_xfer = client.post(
        "/api/inventory/transfer/",
        {
            "product_id": str(product.id),
            "source_warehouse": "WH-A",
            "target_warehouse": "WH-A",
            "quantity": 10,
        },
        format="json",
    )
    assert bad_xfer.status_code == 400

    adj_resp = client.post(
        "/api/inventory/adjust/",
        {
            "product_id": str(product.id),
            "warehouse_code": "WH-B",
            "new_quantity": 38,
            "notes": "Cycle count variance (-2)",
        },
        format="json",
    )
    assert adj_resp.status_code == 200
    assert adj_resp.data["inventory_item"]["quantity"] == 38
    assert adj_resp.data["movement"]["quantity_delta"] == -2


@pytest.mark.django_db
def test_low_stock_alert_trigger_threshold_and_auto_resolve() -> None:
    org = Organization.objects.create(name="Alert Org")
    mgr = User.objects.create_user(
        email="alerts@stock.test",
        password="Password123!",
        full_name="Alert Manager",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )
    product = Product.objects.create(
        organization=org, sku="ALT-1", name="Packaging Tape", reorder_level=20
    )
    client = APIClient()
    client.force_authenticate(user=mgr)

    in_resp = client.post(
        "/api/inventory/stock-in/",
        {"product_id": str(product.id), "warehouse_code": "MAIN", "quantity": 30},
        format="json",
    )
    item_id = in_resp.data["inventory_item"]["id"]

    # Stock-out drops available quantity to 5 <= reorder_level (20) => CRITICAL alert
    client.post(
        "/api/inventory/stock-out/",
        {"product_id": str(product.id), "warehouse_code": "MAIN", "quantity": 25},
        format="json",
    )
    alerts = client.get("/api/inventory/alerts/?is_resolved=false")
    assert alerts.status_code == 200
    assert alerts.data["count"] == 1
    assert alerts.data["results"][0]["severity"] == "CRITICAL"

    low_items = client.get("/api/inventory/low-stock/")
    assert len(low_items.data) == 1

    # Replenishing stock above threshold auto-resolves open alert
    client.post(
        "/api/inventory/stock-in/",
        {"product_id": str(product.id), "warehouse_code": "MAIN", "quantity": 40},
        format="json",
    )
    open_after = client.get("/api/inventory/alerts/?is_resolved=false")
    assert open_after.data["count"] == 0

    # Lowering threshold updates config cleanly
    thresh = client.patch(
        f"/api/inventory/{item_id}/threshold/",
        {"reorder_level": 15, "max_stock_level": 200},
        format="json",
    )
    assert thresh.status_code == 200
    assert thresh.data["reorder_level"] == 15


@pytest.mark.django_db
def test_inventory_ledger_transaction_consistency_and_rollback() -> None:
    org = Organization.objects.create(name="Ledger Consistency Org")
    product = Product.objects.create(organization=org, sku="LEDGER-1", name="Servo Motor")

    record_stock_in(organization=org, product=product, warehouse_code="WH1", quantity=100)
    record_stock_out(organization=org, product=product, warehouse_code="WH1", quantity=25)
    transfer_stock(
        organization=org,
        product=product,
        source_warehouse="WH1",
        target_warehouse="WH2",
        quantity=30,
    )
    adjust_stock(organization=org, product=product, warehouse_code="WH2", new_quantity=35)

    # Failed transfer must roll back cleanly without corrupting balances or ledger
    with pytest.raises(InsufficientStockError):
        transfer_stock(
            organization=org,
            product=product,
            source_warehouse="WH1",
            target_warehouse="WH2",
            quantity=999,
        )

    for item in InventoryItem.objects.filter(organization=org, product=product):
        ledger_sum = (
            StockMovement.objects.filter(inventory_item=item).aggregate(total=Sum("quantity_delta"))[
                "total"
            ]
            or 0
        )
        assert item.quantity == ledger_sum
