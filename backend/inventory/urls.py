"""URL routing for inventory, stock movement, and alert APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from inventory.views import InventoryViewSet, LowStockAlertViewSet, StockMovementViewSet

router = DefaultRouter()
router.register("movements", StockMovementViewSet, basename="stock-movement")
router.register("alerts", LowStockAlertViewSet, basename="low-stock-alert")
router.register("", InventoryViewSet, basename="inventory-item")

urlpatterns = [
    path("", include(router.urls)),
]
