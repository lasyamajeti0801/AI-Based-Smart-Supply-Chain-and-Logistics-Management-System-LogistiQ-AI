"""URL routing for role-based dashboard APIs."""

from django.urls import path

from dashboards.views import (
    AnalystDashboardView,
    CustomerDashboardView,
    DeliveryAgentDashboardView,
    InventoryManagerDashboardView,
    OrgAdminDashboardView,
    SuperAdminDashboardView,
    SupplierDashboardView,
    WarehouseManagerDashboardView,
)

urlpatterns = [
    path("super-admin/", SuperAdminDashboardView.as_view(), name="dashboard-super-admin"),
    path("org-admin/", OrgAdminDashboardView.as_view(), name="dashboard-org-admin"),
    path(
        "warehouse-manager/",
        WarehouseManagerDashboardView.as_view(),
        name="dashboard-warehouse-manager",
    ),
    path(
        "inventory-manager/",
        InventoryManagerDashboardView.as_view(),
        name="dashboard-inventory-manager",
    ),
    path("supplier/", SupplierDashboardView.as_view(), name="dashboard-supplier"),
    path("customer/", CustomerDashboardView.as_view(), name="dashboard-customer"),
    path("delivery-agent/", DeliveryAgentDashboardView.as_view(), name="dashboard-delivery-agent"),
    path("analyst/", AnalystDashboardView.as_view(), name="dashboard-analyst"),
]
