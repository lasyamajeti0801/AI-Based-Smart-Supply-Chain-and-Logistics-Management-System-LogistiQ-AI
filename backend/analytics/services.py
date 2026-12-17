"""Centralized multi-domain business KPI aggregation services grounded in live tenant records."""

from __future__ import annotations

from deliveries.models import Delivery, DeliveryStatus
from django.db.models import Avg, F, Sum
from fleet.models import FuelLog, MaintenanceRecord, Vehicle, VehicleStatus
from inventory.models import InventoryItem
from orders.models import RefundRecord, RefundStatus, SalesOrder, SalesOrderItem, SalesOrderStatus
from organizations.models import Organization
from procurement.models import PurchaseOrder, PurchaseOrderStatus
from shipments.models import Shipment, ShipmentStatus
from suppliers.models import Supplier, SupplierStatus
from warehouses.models import Warehouse


def compute_centralized_overview(org: Organization) -> dict[str, object]:
    """Aggregate live operational KPIs across sales, procurement, inventory, warehouses, and logistics."""
    orders_qs = SalesOrder.objects.filter(organization=org)
    total_orders = orders_qs.count()
    delivered_orders = orders_qs.filter(status=SalesOrderStatus.DELIVERED).count()
    cancelled_orders = orders_qs.filter(status=SalesOrderStatus.CANCELLED).count()
    gross_revenue = float(
        orders_qs.exclude(status=SalesOrderStatus.CANCELLED).aggregate(s=Sum("total_amount"))["s"] or 0.0
    )

    po_qs = PurchaseOrder.objects.filter(organization=org)
    total_pos = po_qs.count()
    po_spend = float(
        po_qs.exclude(status__in=[PurchaseOrderStatus.CANCELLED, PurchaseOrderStatus.REJECTED]).aggregate(
            s=Sum("total_amount")
        )["s"]
        or 0.0
    )

    inv_qs = InventoryItem.objects.filter(organization=org)
    total_units = int(inv_qs.aggregate(s=Sum("quantity"))["s"] or 0)
    low_stock_skus = inv_qs.filter(quantity__lte=F("reorder_level") + F("reserved_quantity")).count()

    wh_qs = Warehouse.objects.filter(organization=org, is_active=True)
    wh_aggs = wh_qs.aggregate(cap=Sum("capacity"), occ=Sum("occupied_units"))
    cap = float(wh_aggs["cap"] or 0.0)
    occ = float(wh_aggs["occ"] or 0.0)

    del_qs = Delivery.objects.filter(organization=org)
    del_done = del_qs.filter(status=DeliveryStatus.DELIVERED)
    del_done_count = del_done.count()
    del_on_time = del_done.filter(
        actual_delivered_at__isnull=False,
        actual_delivered_at__lte=F("scheduled_window_end"),
    ).count()

    ship_qs = Shipment.objects.filter(organization=org)
    active_shipments = ship_qs.filter(
        status__in=[ShipmentStatus.IN_TRANSIT, ShipmentStatus.OUT_FOR_DELIVERY]
    ).count()
    delayed_shipments = ship_qs.filter(status=ShipmentStatus.DELAYED).count()

    sup_qs = Supplier.objects.filter(organization=org, status=SupplierStatus.ACTIVE)
    avg_rel = float(sup_qs.aggregate(a=Avg("reliability_score"))["a"] or 0.0)

    veh_qs = Vehicle.objects.filter(organization=org)

    return {
        "organization": org.name,
        "orders": {
            "total": total_orders,
            "delivered": delivered_orders,
            "cancelled": cancelled_orders,
            "gross_revenue": round(gross_revenue, 2),
        },
        "procurement": {
            "total_purchase_orders": total_pos,
            "committed_spend": round(po_spend, 2),
        },
        "inventory": {
            "sku_locations": inv_qs.count(),
            "total_units_on_hand": total_units,
            "low_stock_count": low_stock_skus,
        },
        "warehouses": {
            "active_facilities": wh_qs.count(),
            "utilization_pct": round((occ / cap) * 100.0, 2) if cap > 0 else 0.0,
        },
        "logistics": {
            "total_deliveries": del_qs.count(),
            "delivered_count": del_done_count,
            "on_time_delivery_rate_pct": (
                round((del_on_time / del_done_count) * 100.0, 2) if del_done_count > 0 else 0.0
            ),
            "active_shipments": active_shipments,
            "delayed_shipments": delayed_shipments,
        },
        "suppliers": {
            "active_count": sup_qs.count(),
            "avg_reliability_score": round(avg_rel, 2),
        },
        "fleet": {
            "total_vehicles": veh_qs.count(),
            "in_maintenance": veh_qs.filter(status=VehicleStatus.MAINTENANCE).count(),
        },
    }


def compute_financial_analytics(org: Organization) -> dict[str, object]:
    """Compute revenue, refunds, procurement spend, fleet/freight costs, and net operating margin."""
    gross_revenue = float(
        SalesOrder.objects.filter(organization=org)
        .exclude(status=SalesOrderStatus.CANCELLED)
        .aggregate(s=Sum("total_amount"))["s"]
        or 0.0
    )
    refunds = float(
        RefundRecord.objects.filter(organization=org, status=RefundStatus.PROCESSED).aggregate(
            s=Sum("amount")
        )["s"]
        or 0.0
    )
    net_revenue = max(0.0, gross_revenue - refunds)

    # Compute COGS from actual product unit_cost * ordered quantity on non-cancelled orders
    sold_items = (
        SalesOrderItem.objects.filter(sales_order__organization=org)
        .exclude(sales_order__status=SalesOrderStatus.CANCELLED)
        .select_related("product")
    )
    cogs = sum(float(it.product.unit_cost) * it.quantity for it in sold_items)

    procurement_spend = float(
        PurchaseOrder.objects.filter(organization=org)
        .exclude(status__in=[PurchaseOrderStatus.CANCELLED, PurchaseOrderStatus.REJECTED])
        .aggregate(s=Sum("total_amount"))["s"]
        or 0.0
    )
    fuel_cost = float(
        FuelLog.objects.filter(organization=org).aggregate(s=Sum("total_cost"))["s"] or 0.0
    )
    maintenance_cost = float(
        MaintenanceRecord.objects.filter(organization=org).aggregate(s=Sum("cost"))["s"] or 0.0
    )
    freight_cost = float(
        Delivery.objects.filter(organization=org)
        .exclude(status=DeliveryStatus.CANCELLED)
        .aggregate(s=Sum("estimated_cost"))["s"]
        or 0.0
    )
    total_operating_expense = round(procurement_spend + fuel_cost + maintenance_cost + freight_cost, 2)
    gross_profit = round(net_revenue - cogs, 2)
    net_margin = round(net_revenue - total_operating_expense, 2)

    monthly_revenue: dict[str, float] = {}
    for so in SalesOrder.objects.filter(organization=org).exclude(status=SalesOrderStatus.CANCELLED):
        key = so.created_at.strftime("%Y-%m")
        monthly_revenue[key] = round(monthly_revenue.get(key, 0.0) + float(so.total_amount), 2)

    monthly_expense: dict[str, float] = {}
    for po in PurchaseOrder.objects.filter(organization=org).exclude(
        status__in=[PurchaseOrderStatus.CANCELLED, PurchaseOrderStatus.REJECTED]
    ):
        key = po.created_at.strftime("%Y-%m")
        monthly_expense[key] = round(monthly_expense.get(key, 0.0) + float(po.total_amount), 2)

    all_months = sorted(set(monthly_revenue.keys()) | set(monthly_expense.keys()))
    monthly_series = [
        {
            "month": m,
            "revenue": monthly_revenue.get(m, 0.0),
            "expenditure": monthly_expense.get(m, 0.0),
        }
        for m in all_months
    ]

    return {
        "gross_revenue": round(gross_revenue, 2),
        "refunds": round(refunds, 2),
        "net_revenue": round(net_revenue, 2),
        "cogs": round(cogs, 2),
        "gross_profit": gross_profit,
        "expenditure_breakdown": {
            "procurement": round(procurement_spend, 2),
            "fleet_fuel": round(fuel_cost, 2),
            "fleet_maintenance": round(maintenance_cost, 2),
            "last_mile_freight": round(freight_cost, 2),
        },
        "total_operating_expense": total_operating_expense,
        "net_operating_margin": net_margin,
        "monthly_trend": monthly_series,
    }
