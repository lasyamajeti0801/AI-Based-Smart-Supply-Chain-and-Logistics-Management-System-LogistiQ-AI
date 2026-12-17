"""URL routing for inventory and stock movement APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from inventory.views import InventoryViewSet, StockMovementViewSet

router = DefaultRouter()
router.register("movements", StockMovementViewSet, basename="stock-movement")
router.register("", InventoryViewSet, basename="inventory-item")

urlpatterns = [
    path("", include(router.urls)),
]
