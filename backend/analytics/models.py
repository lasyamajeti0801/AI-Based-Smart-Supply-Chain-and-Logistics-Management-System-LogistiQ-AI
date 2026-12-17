"""Dataset metadata, ML training runs, and demand forecast persistence models."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from organizations.models import Organization


class MLDataset(models.Model):
    """Metadata for uploaded or generated ML training datasets."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="ml_datasets",
    )
    name = models.CharField(max_length=180)
    dataset_type = models.CharField(max_length=64, default="HISTORICAL_SALES")
    is_synthetic = models.BooleanField(default=False)
    row_count = models.PositiveIntegerField(default=0)
    schema_columns = models.JSONField(default=list)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ForecastRun(models.Model):
    """Persisted demand forecasting experiment and comparative evaluation metrics."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="forecast_runs",
    )
    sku = models.CharField(max_length=64, db_index=True)
    horizon_days = models.PositiveIntegerField(default=14)
    best_model = models.CharField(max_length=64)
    metrics_summary = models.JSONField(default=dict)
    forecast_series = models.JSONField(default=list)
    preprocessing_report = models.JSONField(default=dict)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
