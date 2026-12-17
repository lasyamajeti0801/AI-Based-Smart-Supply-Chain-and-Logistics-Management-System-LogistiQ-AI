"""End-to-end multi-module backend integration suite across all LogistiQ AI services."""

from datetime import timedelta

import pytest
from accounts.models import User, UserRole
from django.utils import timezone
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_complete_supply_chain_lifecycle_e2e() -> None:
    """Exercise full ERP -> Logistics -> ML Analytics -> Audit flow via authenticated HTTP APIs."""
    org = Organization.objects.create(name="GlobalLogistics")
    User.objects.create_user(
        email="ceo@global.io",
        password="Password123!",
        full_name="Org CEO",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    driver_user = User.objects.create_user(
        email="driver@global.io",
        password="Password123!",
        full_name="Alex Courier",
        role=UserRole.DELIVERY_AGENT,
        organization=org,
    )

    client = APIClient()
    # Login via JWT endpoint
    login_resp = client.post(
        "/api/auth/login/",
        {"email": "ceo@global.io", "password": "Password123!"},
        format="json",
    )
    assert login_resp.status_code == 200
    token = login_resp.data["tokens"]["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    # 1. Supplier & Product & Warehouse setup
    sup_resp = client.post(
        "/api/suppliers/",
        {
            "name": "Nordic Components",
            "code": "NC-01",
            "contact_email": "supply@nordic.io",
            "lead_time_days": 5,
            "reliability_score": 92.0,
        },
        format="json",
    )
    assert sup_resp.status_code == 201
    sup_id = sup_resp.data["id"]

    prod_resp = client.post(
        "/api/products/",
        {
            "sku": "E2E-PUMP-9",
            "name": "Hydraulic Pump",
            "preferred_supplier": sup_id,
            "unit_cost": "100.00",
            "selling_price": "220.00",
            "reorder_level": 15,
        },
        format="json",
    )
    assert prod_resp.status_code == 201
    prod_id = prod_resp.data["id"]

    wh_resp = client.post(
        "/api/warehouses/",
        {"name": "Austin Main", "code": "MAIN", "capacity": 5000, "city": "Austin"},
        format="json",
    )
    assert wh_resp.status_code == 201
    wh_id = wh_resp.data["id"]

    # 2. Procurement flow: PO -> Submit -> Approve -> Receive (auto-stocks inventory)
    po_resp = client.post(
        "/api/procurement/purchase-orders/",
        {
            "supplier": sup_id,
            "warehouse": wh_id,
            "po_number": "PO-E2E-1",
            "items": [{"product": prod_id, "quantity_ordered": 50, "unit_cost": "100.00"}],
        },
        format="json",
    )
    assert po_resp.status_code == 201
    po_id = po_resp.data["id"]
    po_item_id = po_resp.data["items"][0]["id"]
    assert client.post(f"/api/procurement/purchase-orders/{po_id}/submit/").status_code == 200
    assert client.post(f"/api/procurement/purchase-orders/{po_id}/approve/").status_code == 200
    gr_resp = client.post(
        f"/api/procurement/purchase-orders/{po_id}/receive/",
        {
            "receipt_number": "GR-E2E-1",
            "lines": [{"item_id": po_item_id, "quantity": 50}],
        },
        format="json",
    )
    assert gr_resp.status_code == 201

    # 3. Customer & Sales Order fulfillment
    cust_resp = client.post(
        "/api/orders/customers/",
        {"name": "Metro Hospital", "code": "MH-01", "email": "orders@metro.org"},
        format="json",
    )
    assert cust_resp.status_code == 201
    cust_id = cust_resp.data["id"]

    so_resp = client.post(
        "/api/orders/sales-orders/",
        {
            "customer": cust_id,
            "warehouse": wh_id,
            "order_number": "SO-E2E-1",
            "items": [{"product": prod_id, "quantity": 10, "unit_price": "220.00"}],
        },
        format="json",
    )
    assert so_resp.status_code == 201
    so_id = so_resp.data["id"]
    assert client.post(f"/api/orders/sales-orders/{so_id}/reserve/").status_code == 200
    assert client.post(f"/api/orders/sales-orders/{so_id}/ship/").status_code == 200
    assert client.post(f"/api/orders/sales-orders/{so_id}/deliver/").status_code == 200

    # 4. Delivery, Fleet, and Shipment Tracking
    veh_resp = client.post(
        "/api/fleet/vehicles/",
        {"registration_number": "E2E-TRK-1", "make_model": "Freightliner eM2"},
        format="json",
    )
    assert veh_resp.status_code == 201

    now = timezone.now()
    del_resp = client.post(
        "/api/deliveries/",
        {
            "sales_order": so_id,
            "warehouse": wh_id,
            "recipient_name": "Metro Receiving",
            "destination_address": "100 Medical Pkwy",
            "scheduled_window_start": (now + timedelta(hours=1)).isoformat(),
            "scheduled_window_end": (now + timedelta(hours=4)).isoformat(),
            "distance_km": 15.0,
            "estimated_cost": "40.00",
        },
        format="json",
    )
    assert del_resp.status_code == 201
    del_id = del_resp.data["id"]
    assert (
        client.post(
            f"/api/deliveries/{del_id}/assign/",
            {"agent": str(driver_user.id), "vehicle_label": "E2E-TRK-1"},
            format="json",
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/deliveries/{del_id}/proof-of-delivery/",
            {"recipient_name": "Dr. Lee", "signature_code": "SIG-OK"},
            format="json",
        ).status_code
        == 201
    )

    ship_resp = client.post(
        "/api/shipments/",
        {
            "origin_name": "Austin Main",
            "destination_name": "Metro Hospital",
            "scheduled_eta": (now + timedelta(hours=3)).isoformat(),
        },
        format="json",
    )
    assert ship_resp.status_code == 201

    # 5. Executive Analytics, Stock Optimization, Reports & Audit Trail verification
    overview = client.get("/api/analytics/overview/")
    assert overview.status_code == 200
    assert overview.data["orders"]["delivered"] == 1
    assert overview.data["orders"]["gross_revenue"] == 2200.0
    assert overview.data["procurement"]["committed_spend"] == 5000.0
    assert overview.data["logistics"]["delivered_count"] == 1

    stock_opt = client.get("/api/analytics/stock-optimization/")
    assert stock_opt.status_code == 200
    assert stock_opt.data["summary"]["total_skus"] == 1

    recs = client.get("/api/analytics/recommendations/")
    assert recs.status_code == 200

    audit_resp = client.get("/api/audit/")
    assert audit_resp.status_code == 200
    assert audit_resp.data["count"] >= 5
