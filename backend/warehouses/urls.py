"""URL routing for warehouse and storage location APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from warehouses.views import StorageLocationViewSet, WarehouseViewSet

router = DefaultRouter()
router.register("locations", StorageLocationViewSet, basename="storage-location")
router.register("", WarehouseViewSet, basename="warehouse")

urlpatterns = [
    path("", include(router.urls)),
]
