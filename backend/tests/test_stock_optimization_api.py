"""API tests for AI stock optimization recommendations and what-if simulations."""

from decimal import Decimal

import pytest
from accounts.models import User, UserRole
from inventory.models import InventoryItem
from orders.models import Customer, SalesOrder, SalesOrderItem
from organizations.models import Organization
from products.models import Product
from rest_framework.test import APIClient
from suppliers.models import Supplier


@pytest.mark.django_db
def test_stock_optimization_recommendations_and_simulation() -> None:
    org = Organization.objects.create(name="OptCorp")
    inv_mgr = User.objects.create_user(
        email="inv-opt@opt.com",
        password="Password123!",
        full_name="Inventory Lead",
        role=UserRole.INVENTORY_MANAGER,
        organization=org,
    )

    supplier = Supplier.objects.create(
        organization=org,
        name="FastParts",
        code="FP-01",
        contact_email="fp@example.com",
        lead_time_days=6,
    )
    prod = Product.objects.create(
        organization=org,
        preferred_supplier=supplier,
        sku="OPT-100",
        name="Industrial Bearing",
        unit_cost=Decimal("25.00"),
        selling_price=Decimal("45.00"),
        reorder_level=30,
    )
    InventoryItem.objects.create(
        organization=org,
        product=prod,
        warehouse_code="MAIN",
        quantity=12,
        reserved_quantity=0,
        reorder_level=30,
    )
    customer = Customer.objects.create(
        organization=org,
        name="BuyerCo",
        code="BC-01",
        email="buyer@example.com",
    )
    so = SalesOrder.objects.create(organization=org, customer=customer, order_number="SO-OPT-1")
    SalesOrderItem.objects.create(sales_order=so, product=prod, quantity=180, unit_price=Decimal("45.00"))

    client = APIClient()
    client.force_authenticate(user=inv_mgr)

    resp = client.get("/api/analytics/stock-optimization/?service_level=0.95")
    assert resp.status_code == 200
    assert resp.data["summary"]["total_skus"] == 1
    assert resp.data["summary"]["urgent_reorders"] == 1
    row = resp.data["results"][0]
    assert row["sku"] == "OPT-100"
    assert row["demand_source"] == "sales_orders_30d"
    assert row["recommended_action"] == "REORDER_URGENT"
    assert row["recommended_order_qty"] > 0

    sim_resp = client.post(
        "/api/analytics/stock-optimization/",
        {
            "sku": "SIM-99",
            "current_net_stock": 20,
            "avg_daily_demand": 10.0,
            "demand_std": 2.0,
            "avg_lead_time_days": 5.0,
        },
        format="json",
    )
    assert sim_resp.status_code == 200
    assert sim_resp.data["sku"] == "SIM-99"
    assert sim_resp.data["recommended_action"] == "REORDER_URGENT"
