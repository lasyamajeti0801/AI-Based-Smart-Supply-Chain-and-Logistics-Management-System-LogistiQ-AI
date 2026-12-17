"""Tests for Product and Category database models and constraints."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from organizations.models import Organization
from products.models import Category, Product


@pytest.mark.django_db
def test_product_and_category_constraints() -> None:
    org_a = Organization.objects.create(name="Catalog Org A")
    org_b = Organization.objects.create(name="Catalog Org B")

    parent = Category.objects.create(organization=org_a, name="Electronics", code="ELEC")
    child = Category.objects.create(
        organization=org_a,
        name="Sensors",
        code="SENS",
        parent=parent,
    )
    assert child.parent_id == parent.id

    p1 = Product.objects.create(
        organization=org_a,
        category=child,
        sku="SKU-1001",
        barcode="8901234567890",
        name="IoT Temperature Sensor",
        unit_cost=Decimal("18.50"),
        selling_price=Decimal("32.00"),
    )
    assert p1.sku == "SKU-1001"

    # Same SKU allowed across organizations
    p_other = Product.objects.create(
        organization=org_b,
        sku="SKU-1001",
        name="IoT Temperature Sensor B",
    )
    assert p_other.id != p1.id

    # Duplicate SKU within same organization rejected
    with pytest.raises(IntegrityError), transaction.atomic():
        Product.objects.create(organization=org_a, sku="SKU-1001", name="Duplicate SKU")
