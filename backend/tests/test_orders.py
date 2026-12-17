"""Tests for Customer, SalesOrder, and SalesOrderItem models."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from orders.models import Customer, SalesOrder, SalesOrderItem
from organizations.models import Organization
from products.models import Product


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
