"""Tests for Customer, SalesOrder, and SalesOrderItem models."""

from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from django.db import IntegrityError, transaction
from orders.models import Customer, SalesOrder, SalesOrderItem
from organizations.models import Organization
from products.models import Product
from rest_framework.test import APIClient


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
