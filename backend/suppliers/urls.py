"""URL routing for supplier management endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from suppliers.views import SupplierContractViewSet, SupplierScorecardViewSet, SupplierViewSet

router = DefaultRouter()
router.register("contracts", SupplierContractViewSet, basename="supplier-contract")
router.register("scorecards", SupplierScorecardViewSet, basename="supplier-scorecard")
router.register("", SupplierViewSet, basename="supplier")

urlpatterns = [
    path("", include(router.urls)),
]
