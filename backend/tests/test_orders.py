"""Tests for Customer, SalesOrder, and SalesOrderItem models."""

from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from inventory.models import InventoryItem
from inventory.services import record_stock_in
from orders.models import Customer, SalesOrder, SalesOrderItem
from organizations.models import Organization
from products.models import Product
from rest_framework.test import APIClient
from warehouses.models import Warehouse


@pytest.mark.django_db
def test_customer_and_sales_order_models() -> None:
    org = Organization.objects.create(name="Order Model Org")
    customer = Customer.objects.create(
        organization=org,
        name="Acme Retail",
        code="CUST-01",
        email="orders@acme-retail.test",
        city="Chicago",
        latitude=41.8781,
        longitude=-87.6298,
    )
    prod = Product.objects.create(
        organization=org, sku="ORD-SKU-1", name="Scanner", selling_price=Decimal("45.00")
    )
    order = SalesOrder.objects.create(
        organization=org, order_number="SO-1001", customer=customer
    )
    SalesOrderItem.objects.create(
        sales_order=order, product=prod, quantity=4, unit_price=Decimal("45.00")
    )
    assert order.recalculate_total() == Decimal("180.00")

    with pytest.raises(IntegrityError), transaction.atomic():
        Customer.objects.create(
            organization=org, name="Dup", code="CUST-01", email="dup@test.io"
        )


@pytest.mark.django_db
def test_sales_order_creation_validation_and_customer_scoping() -> None:
    org = Organization.objects.create(name="Sales API Org")
    cust_user = User.objects.create_user(
        email="buyer@cust.test",
        password="Password123!",
        full_name="Customer Buyer",
        role=UserRole.CUSTOMER,
        organization=org,
    )
    other_cust_user = User.objects.create_user(
        email="other@cust.test",
        password="Password123!",
        full_name="Other Buyer",
        role=UserRole.CUSTOMER,
        organization=org,
    )
    customer = Customer.objects.create(
        organization=org, user=cust_user, name="Buyer Co", code="BC-1", email="buyer@cust.test"
    )
    prod = Product.objects.create(
        organization=org, sku="SO-ITEM-1", name="Barcode Reader", selling_price=Decimal("80.00")
    )

    client = APIClient()
    client.force_authenticate(user=cust_user)

    # Empty items rejected
    bad_order = client.post(
        "/api/orders/sales-orders/",
        {"order_number": "SO-EMPTY", "customer": str(customer.id), "items": []},
        format="json",
    )
    assert bad_order.status_code == 400

    # Unit price defaults to product.selling_price when omitted
    ok_order = client.post(
        "/api/orders/sales-orders/",
        {
            "order_number": "SO-2026-01",
            "customer": str(customer.id),
            "items": [{"product": str(prod.id), "quantity": 3}],
        },
        format="json",
    )
    assert ok_order.status_code == 201
    assert ok_order.data["total_amount"] == "240.00"

    # Other customer cannot see buyer's order
    client.force_authenticate(user=other_cust_user)
    assert client.get("/api/orders/sales-orders/").data["count"] == 0


@pytest.mark.django_db
def test_order_stock_reservation_and_fulfillment_pipeline() -> None:
    org = Organization.objects.create(name="Fulfillment Org")
    mgr = User.objects.create_user(
        email="fulfill@orders.test",
        password="Password123!",
        full_name="Fulfillment Mgr",
        role=UserRole.WAREHOUSE_MANAGER,
        organization=org,
    )
    wh = Warehouse.objects.create(organization=org, name="Order Hub", code="OH-1")
    customer = Customer.objects.create(
        organization=org, name="Retail Chain", code="RC-1", email="rc@test.io"
    )
    prod = Product.objects.create(
        organization=org, sku="FUL-1", name="POS Terminal", selling_price=Decimal("200.00")
    )
    record_stock_in(organization=org, product=prod, warehouse_code="OH-1", quantity=15)

    client = APIClient()
    client.force_authenticate(user=mgr)

    # Order exceeding available stock fails reservation cleanly
    big_order = client.post(
        "/api/orders/sales-orders/",
        {
            "order_number": "SO-BIG",
            "customer": str(customer.id),
            "warehouse": str(wh.id),
            "items": [{"product": str(prod.id), "quantity": 25}],
        },
        format="json",
    ).data
    assert client.post(f"/api/orders/sales-orders/{big_order['id']}/reserve/").status_code == 400

    order = client.post(
        "/api/orders/sales-orders/",
        {
            "order_number": "SO-FUL-01",
            "customer": str(customer.id),
            "warehouse": str(wh.id),
            "items": [{"product": str(prod.id), "quantity": 6}],
        },
        format="json",
    ).data
    order_id = order["id"]

    res_resp = client.post(f"/api/orders/sales-orders/{order_id}/reserve/")
    assert res_resp.status_code == 200
    assert res_resp.data["status"] == "RESERVED"

    inv = InventoryItem.objects.get(organization=org, product=prod, warehouse_code="OH-1")
    assert inv.quantity == 15
    assert inv.reserved_quantity == 6
    assert inv.available_quantity == 9

    ship_resp = client.post(f"/api/orders/sales-orders/{order_id}/ship/")
    assert ship_resp.status_code == 200
    assert ship_resp.data["status"] == "SHIPPED"

    inv.refresh_from_db()
    assert inv.quantity == 9
    assert inv.reserved_quantity == 0

    del_resp = client.post(f"/api/orders/sales-orders/{order_id}/deliver/")
    assert del_resp.status_code == 200
    assert del_resp.data["status"] == "DELIVERED"


@pytest.mark.django_db
def test_order_cancellation_releases_stock_and_return_creates_refund() -> None:
    org = Organization.objects.create(name="Returns Org")
    mgr = User.objects.create_user(
        email="ret@orders.test",
        password="Password123!",
        full_name="Returns Mgr",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    wh = Warehouse.objects.create(organization=org, name="Returns Hub", code="RET-WH")
    customer = Customer.objects.create(
        organization=org, name="Return Buyer", code="RB-1", email="rb@test.io"
    )
    prod = Product.objects.create(
        organization=org, sku="RET-1", name="Tablet Stand", selling_price=Decimal("50.00")
    )
    record_stock_in(organization=org, product=prod, warehouse_code="RET-WH", quantity=20)

    client = APIClient()
    client.force_authenticate(user=mgr)

    # Order 1: reserve 5 then cancel -> reservation released back to 20 available
    o1 = client.post(
        "/api/orders/sales-orders/",
        {
            "order_number": "SO-CAN-1",
            "customer": str(customer.id),
            "warehouse": str(wh.id),
            "items": [{"product": str(prod.id), "quantity": 5}],
        },
        format="json",
    ).data
    client.post(f"/api/orders/sales-orders/{o1['id']}/reserve/")
    can_resp = client.post(f"/api/orders/sales-orders/{o1['id']}/cancel/")
    assert can_resp.status_code == 200
    assert can_resp.data["status"] == "CANCELLED"
    inv = InventoryItem.objects.get(organization=org, product=prod, warehouse_code="RET-WH")
    assert inv.reserved_quantity == 0
    assert inv.available_quantity == 20

    # Order 2: reserve -> ship -> deliver -> return with restock & refund
    o2 = client.post(
        "/api/orders/sales-orders/",
        {
            "order_number": "SO-RET-2",
            "customer": str(customer.id),
            "warehouse": str(wh.id),
            "items": [{"product": str(prod.id), "quantity": 4}],
        },
        format="json",
    ).data
    client.post(f"/api/orders/sales-orders/{o2['id']}/reserve/")
    client.post(f"/api/orders/sales-orders/{o2['id']}/ship/")
    client.post(f"/api/orders/sales-orders/{o2['id']}/deliver/")

    ret_resp = client.post(
        f"/api/orders/sales-orders/{o2['id']}/return/",
        {"rma_number": "RMA-2026-01", "reason": "Damaged box", "restock_items": True},
        format="json",
    )
    assert ret_resp.status_code == 201
    assert ret_resp.data["return"]["status"] == "RESTOCKED"
    assert ret_resp.data["refund"]["amount"] == "200.00"
    inv.refresh_from_db()
    assert inv.quantity == 20
