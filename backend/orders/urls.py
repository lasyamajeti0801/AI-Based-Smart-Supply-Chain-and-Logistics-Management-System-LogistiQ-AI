"""URL routing for customer and sales order endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from orders.views import CustomerViewSet, SalesOrderViewSet

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("sales-orders", SalesOrderViewSet, basename="sales-order")

urlpatterns = [
    path("", include(router.urls)),
]
