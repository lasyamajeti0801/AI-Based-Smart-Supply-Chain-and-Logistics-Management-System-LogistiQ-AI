from django.urls import include, path
from rest_framework.routers import DefaultRouter

from shipments.views import ShipmentViewSet

router = DefaultRouter()
router.register("", ShipmentViewSet, basename="shipment")

urlpatterns = [
    path("", include(router.urls)),
]
