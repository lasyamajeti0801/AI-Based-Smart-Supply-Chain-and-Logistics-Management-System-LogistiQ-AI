"""URL routing for procurement and purchase order APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from procurement.views import PurchaseOrderViewSet

router = DefaultRouter()
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")

urlpatterns = [
    path("", include(router.urls)),
]
