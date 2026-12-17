"""URL routing for role-based dashboard APIs."""

from django.urls import path

from dashboards.views import OrgAdminDashboardView, SuperAdminDashboardView

urlpatterns = [
    path("super-admin/", SuperAdminDashboardView.as_view(), name="dashboard-super-admin"),
    path("org-admin/", OrgAdminDashboardView.as_view(), name="dashboard-org-admin"),
]
