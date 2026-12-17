from django.urls import include, path
from rest_framework.routers import DefaultRouter

from fleet.views import DriverViewSet, FuelLogViewSet, MaintenanceRecordViewSet, VehicleViewSet

router = DefaultRouter()
router.register("vehicles", VehicleViewSet, basename="vehicle")
router.register("drivers", DriverViewSet, basename="driver")
router.register("maintenance", MaintenanceRecordViewSet, basename="maintenance")
router.register("fuel-logs", FuelLogViewSet, basename="fuel-log")

urlpatterns = [
    path("", include(router.urls)),
]
