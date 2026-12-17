"""URL routing for customers, sales orders, returns, and refunds."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from orders.views import (
    CustomerViewSet,
    OrderReturnViewSet,
    RefundRecordViewSet,
    SalesOrderViewSet,
)

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("sales-orders", SalesOrderViewSet, basename="sales-order")
router.register("returns", OrderReturnViewSet, basename="order-return")
router.register("refunds", RefundRecordViewSet, basename="refund-record")

urlpatterns = [
    path("", include(router.urls)),
]
