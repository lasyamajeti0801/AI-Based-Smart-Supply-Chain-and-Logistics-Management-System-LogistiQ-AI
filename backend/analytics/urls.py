from django.urls import include, path
from rest_framework.routers import DefaultRouter

from analytics.views import (
    BusinessAnalyticsOverviewView,
    ExportReportView,
    FinancialAnalyticsView,
    ForecastViewSet,
    MLDatasetViewSet,
    StockOptimizationView,
)

router = DefaultRouter()
router.register("forecasting", ForecastViewSet, basename="forecasting")
router.register("datasets", MLDatasetViewSet, basename="ml-dataset")

urlpatterns = [
    path("overview/", BusinessAnalyticsOverviewView.as_view(), name="analytics-overview"),
    path("financials/", FinancialAnalyticsView.as_view(), name="analytics-financials"),
    path("export-report/", ExportReportView.as_view(), name="analytics-export-report"),
    path("stock-optimization/", StockOptimizationView.as_view(), name="stock-optimization"),
    path("", include(router.urls)),
]
