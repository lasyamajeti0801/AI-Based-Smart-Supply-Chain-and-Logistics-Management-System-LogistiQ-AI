"""URL routing for analytics and AI forecasting endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from analytics.views import ForecastViewSet, MLDatasetViewSet

router = DefaultRouter()
router.register("forecasting", ForecastViewSet, basename="forecasting")
router.register("datasets", MLDatasetViewSet, basename="ml-dataset")

urlpatterns = [
    path("", include(router.urls)),
]
