"""URL routing for warehouse, storage location, bin allocation, and picking APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from warehouses.views import (
    BinAllocationViewSet,
    PickingTaskViewSet,
    StorageLocationViewSet,
    WarehouseViewSet,
)

router = DefaultRouter()
router.register("locations", StorageLocationViewSet, basename="storage-location")
router.register("allocations", BinAllocationViewSet, basename="bin-allocation")
router.register("picking-tasks", PickingTaskViewSet, basename="picking-task")
router.register("", WarehouseViewSet, basename="warehouse")

urlpatterns = [
    path("", include(router.urls)),
]
