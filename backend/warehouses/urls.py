"""URL routing for warehouse, storage location, and bin allocation APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from warehouses.views import BinAllocationViewSet, StorageLocationViewSet, WarehouseViewSet

router = DefaultRouter()
router.register("locations", StorageLocationViewSet, basename="storage-location")
router.register("allocations", BinAllocationViewSet, basename="bin-allocation")
router.register("", WarehouseViewSet, basename="warehouse")

urlpatterns = [
    path("", include(router.urls)),
]
