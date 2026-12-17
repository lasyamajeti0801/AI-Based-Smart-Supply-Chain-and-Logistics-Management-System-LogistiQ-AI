"""Serializers for ML dataset metadata and demand forecasting runs."""

from rest_framework import serializers

from analytics.models import ForecastRun, MLDataset


class MLDatasetSerializer(serializers.ModelSerializer):
    class Meta:
        model = MLDataset
        fields = (
            "id",
            "organization",
            "name",
            "dataset_type",
            "is_synthetic",
            "row_count",
            "schema_columns",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")


class ForecastRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = ForecastRun
        fields = (
            "id",
            "organization",
            "sku",
            "horizon_days",
            "best_model",
            "metrics_summary",
            "forecast_series",
            "preprocessing_report",
            "created_at",
        )
        read_only_fields = ("id", "organization", "created_at")


class ForecastRequestSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    horizon_days = serializers.IntegerField(min_value=1, max_value=60, default=14)
    records = serializers.ListField(child=serializers.DictField(), required=False)
