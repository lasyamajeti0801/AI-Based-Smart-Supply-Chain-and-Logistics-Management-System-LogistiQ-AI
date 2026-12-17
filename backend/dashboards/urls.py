"""URL routing for role-based dashboard APIs."""

from django.urls import path

from dashboards.views import (
    InventoryManagerDashboardView,
    OrgAdminDashboardView,
    SuperAdminDashboardView,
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
]
