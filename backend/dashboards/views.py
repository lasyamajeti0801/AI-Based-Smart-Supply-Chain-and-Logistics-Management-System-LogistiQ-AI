"""Role-based dashboard views backed by real database records."""

from accounts.models import User, UserRole
from accounts.permissions import HasRolePermission, IsOrgAdminOrSuperAdmin, IsSuperAdmin
from django.apps import apps
from django.db.models import Count, Sum
from drf_spectacular.utils import extend_schema
from organizations.models import Organization
from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


def _safe_model(app_label: str, model_name: str):
    try:
        return apps.get_model(app_label, model_name)
    except LookupError:
        return None


def _resolve_target_org(request: Request) -> Organization | None:
    if request.user.role == UserRole.SUPER_ADMIN:
        org_id = request.query_params.get("organization_id")
        if org_id:
            return Organization.objects.filter(id=org_id).first()
    return request.user.organization


class SuperAdminDashboardView(APIView):
    """Platform-wide telemetry and organization overview for Super Admins."""

    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        orgs = Organization.objects.annotate(user_count=Count("users")).order_by("-created_at")
        role_counts = list(User.objects.values("role").annotate(count=Count("id")).order_by("role"))
        return Response(
            {
                "role": "SUPER_ADMIN",
                "kpis": {
                    "total_organizations": Organization.objects.count(),
                    "active_organizations": Organization.objects.filter(is_active=True).count(),
                    "total_users": User.objects.count(),
                    "active_users": User.objects.filter(is_active=True).count(),
                },
                "role_distribution": role_counts,
                "organizations": [
                    {
                        "id": str(o.id),
                        "name": o.name,
                        "code": o.code,
                        "industry": o.industry,
                        "is_active": o.is_active,
                        "user_count": o.user_count,
                    }
                    for o in orgs[:25]
                ],
            }
        )


class OrgAdminDashboardView(APIView):
    """Organization-scoped management metrics and user roster."""

    permission_classes = [permissions.IsAuthenticated, IsOrgAdminOrSuperAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response(
                {
                    "role": request.user.role,
                    "organization": None,
                    "kpis": {"total_members": 0, "active_members": 0, "verified_members": 0},
                    "role_breakdown": [],
                    "members": [],
                }
            )
        members_qs = User.objects.filter(organization=org).order_by("-created_at")
        role_breakdown = list(members_qs.values("role").annotate(count=Count("id")).order_by("role"))
        return Response(
            {
                "role": request.user.role,
                "organization": {
                    "id": str(org.id),
                    "name": org.name,
                    "code": org.code,
                    "industry": org.industry,
                    "currency": org.currency,
                    "timezone": org.timezone,
                    "settings": org.settings,
                },
                "kpis": {
                    "total_members": members_qs.count(),
                    "active_members": members_qs.filter(is_active=True).count(),
                    "verified_members": members_qs.filter(is_verified=True).count(),
                },
                "role_breakdown": role_breakdown,
                "members": [
                    {
                        "id": str(m.id),
                        "email": m.email,
                        "full_name": m.full_name,
                        "role": m.role,
                        "is_active": m.is_active,
                    }
                    for m in members_qs[:50]
                ],
            }
        )


class WarehouseManagerDashboardView(APIView):
    """Warehouse operations telemetry scoped to user's organization."""

    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    required_capability = "warehouses:read"

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response({"role": request.user.role, "kpis": {}, "warehouses": []})

        warehouse_model = _safe_model("warehouses", "Warehouse")
        pick_model = _safe_model("warehouses", "PickingTask")
        warehouses_qs = warehouse_model.objects.filter(organization=org) if warehouse_model else None
        pending_picks = (
            pick_model.objects.filter(organization=org, status="PENDING").count()
            if pick_model
            else 0
        )

        warehouse_list = []
        total_capacity = 0
        if warehouses_qs is not None:
            for wh in warehouses_qs[:20]:
                total_capacity += getattr(wh, "capacity", 0) or 0
                warehouse_list.append(
                    {
                        "id": str(wh.id),
                        "name": wh.name,
                        "code": getattr(wh, "code", ""),
                        "capacity": getattr(wh, "capacity", 0),
                    }
                )

        return Response(
            {
                "role": request.user.role,
                "organization_name": org.name,
                "kpis": {
                    "total_warehouses": warehouses_qs.count() if warehouses_qs is not None else 0,
                    "total_capacity_units": total_capacity,
                    "pending_picking_tasks": pending_picks,
                    "warehouse_staff": User.objects.filter(
                        organization=org, role=UserRole.WAREHOUSE_MANAGER, is_active=True
                    ).count(),
                },
                "warehouses": warehouse_list,
            }
        )


class InventoryManagerDashboardView(APIView):
    """Inventory health, stock valuation, and reorder threshold telemetry."""

    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    required_capability = "inventory:read"

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response({"role": request.user.role, "kpis": {}, "low_stock_items": []})

        inv_model = _safe_model("inventory", "InventoryItem")
        product_model = _safe_model("products", "Product")

        total_skus = product_model.objects.filter(organization=org).count() if product_model else 0
        total_units = 0
        low_stock_items = []
        if inv_model is not None:
            qs = inv_model.objects.filter(organization=org)
            total_units = qs.aggregate(total=Sum("quantity"))["total"] or 0
            for item in qs.select_related("product")[:25]:
                if item.quantity <= item.reorder_level:
                    low_stock_items.append(
                        {
                            "id": str(item.id),
                            "sku": item.product.sku,
                            "name": item.product.name,
                            "quantity": item.quantity,
                            "reorder_level": item.reorder_level,
                        }
                    )

        return Response(
            {
                "role": request.user.role,
                "organization_name": org.name,
                "kpis": {
                    "total_skus": total_skus,
                    "total_units_on_hand": total_units,
                    "low_stock_count": len(low_stock_items),
                    "default_reorder_threshold": org.settings.get("default_reorder_threshold", 25),
                },
                "low_stock_items": low_stock_items,
            }
        )


class SupplierDashboardView(APIView):
    """Supplier portal summary for purchase orders and fulfillment metrics."""

    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    allowed_roles = {UserRole.SUPER_ADMIN, UserRole.ORG_ADMIN, UserRole.SUPPLIER}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response({"role": request.user.role, "kpis": {}, "recent_orders": []})
        po_model = _safe_model("procurement", "PurchaseOrder")
        po_qs = po_model.objects.filter(organization=org) if po_model else None
        open_pos = po_qs.exclude(status="RECEIVED").count() if po_qs is not None else 0
        total_pos = po_qs.count() if po_qs is not None else 0
        return Response(
            {
                "role": request.user.role,
                "organization_name": org.name,
                "kpis": {
                    "total_purchase_orders": total_pos,
                    "open_purchase_orders": open_pos,
                    "supplier_contacts": User.objects.filter(
                        organization=org, role=UserRole.SUPPLIER, is_active=True
                    ).count(),
                },
                "recent_orders": [],
            }
        )


class CustomerDashboardView(APIView):
    """Customer order history and live shipment visibility summary."""

    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    allowed_roles = {UserRole.SUPER_ADMIN, UserRole.ORG_ADMIN, UserRole.CUSTOMER}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response({"role": request.user.role, "kpis": {}, "orders": []})
        order_model = _safe_model("orders", "SalesOrder")
        orders_qs = order_model.objects.filter(organization=org) if order_model else None
        if orders_qs is not None and request.user.role == UserRole.CUSTOMER:
            orders_qs = orders_qs.filter(created_by=request.user)
        return Response(
            {
                "role": request.user.role,
                "organization_name": org.name,
                "kpis": {
                    "total_orders": orders_qs.count() if orders_qs is not None else 0,
                    "in_transit_orders": orders_qs.filter(status="SHIPPED").count()
                    if orders_qs is not None
                    else 0,
                },
                "orders": [],
            }
        )


class DeliveryAgentDashboardView(APIView):
    """Delivery agent assigned stops and proof-of-delivery summary."""

    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    allowed_roles = {UserRole.SUPER_ADMIN, UserRole.ORG_ADMIN, UserRole.DELIVERY_AGENT}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response({"role": request.user.role, "kpis": {}, "assignments": []})
        delivery_model = _safe_model("deliveries", "Delivery")
        del_qs = delivery_model.objects.filter(organization=org) if delivery_model else None
        return Response(
            {
                "role": request.user.role,
                "organization_name": org.name,
                "kpis": {
                    "assigned_deliveries": del_qs.count() if del_qs is not None else 0,
                    "completed_deliveries": del_qs.filter(status="DELIVERED").count()
                    if del_qs is not None
                    else 0,
                },
                "assignments": [],
            }
        )


class AnalystDashboardView(APIView):
    """Cross-domain supply chain KPI summary for Supply Chain Analysts."""

    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    required_capability = "analytics:read"

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        org = _resolve_target_org(request)
        if not org:
            return Response(
                {
                    "role": request.user.role,
                    "kpis": {},
                    "domain_summary": [],
                }
            )

        domain_models = [
            ("Suppliers", "suppliers", "Supplier"),
            ("Products", "products", "Product"),
            ("Warehouses", "warehouses", "Warehouse"),
            ("Purchase Orders", "procurement", "PurchaseOrder"),
            ("Sales Orders", "orders", "SalesOrder"),
            ("Deliveries", "deliveries", "Delivery"),
        ]
        domain_summary = []
        counts: dict[str, int] = {}
        for label, app_label, model_name in domain_models:
            model = _safe_model(app_label, model_name)
            val = model.objects.filter(organization=org).count() if model is not None else 0
            counts[label] = val
            domain_summary.append({"domain": label, "records": val})

        active_users = User.objects.filter(organization=org, is_active=True).count()
        return Response(
            {
                "role": request.user.role,
                "organization_name": org.name,
                "kpis": {
                    "active_users": active_users,
                    "suppliers": counts["Suppliers"],
                    "products": counts["Products"],
                    "warehouses": counts["Warehouses"],
                    "orders": counts["Sales Orders"],
                },
                "domain_summary": domain_summary,
            }
        )
