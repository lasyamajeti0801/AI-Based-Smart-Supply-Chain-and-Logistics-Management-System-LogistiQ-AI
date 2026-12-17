from django.contrib import admin

from analytics.models import ForecastRun, MLDataset


@admin.register(MLDataset)
class MLDatasetAdmin(admin.ModelAdmin):
    list_display = ("name", "dataset_type", "is_synthetic", "row_count", "created_at")


@admin.register(ForecastRun)
class ForecastRunAdmin(admin.ModelAdmin):
    list_display = ("sku", "best_model", "horizon_days", "organization", "created_at")
