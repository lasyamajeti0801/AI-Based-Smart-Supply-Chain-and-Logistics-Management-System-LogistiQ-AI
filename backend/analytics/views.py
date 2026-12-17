"""Analytics & ML forecasting API views."""

from __future__ import annotations

import dataclasses
import io

import pandas as pd
from accounts.permissions import HasRolePermission
from drf_spectacular.utils import extend_schema
from orders.models import SalesOrderItem
from organizations.mixins import TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from analytics.models import ForecastRun, MLDataset
from analytics.serializers import (
    ForecastRequestSerializer,
    ForecastRunSerializer,
    MLDatasetSerializer,
)
from ml.forecasting.lstm_model import forecast_lstm
from ml.forecasting.statistical import forecast_statistical
from ml.forecasting.xgboost_model import forecast_xgboost
from ml.preprocessing.sales_pipeline import preprocess_sales_data


class ForecastViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Run comparative Statistical, XGBoost, and LSTM demand forecasting pipelines."""

    queryset = ForecastRun.objects.all()
    serializer_class = ForecastRunSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filterset_fields = ["sku", "best_model"]

    @property
    def required_capability(self) -> str:
        if self.action == "run_forecast":
            return "ml:run"
        return "analytics:read"

    @action(detail=False, methods=["post"], url_path="run")
    @extend_schema(request=ForecastRequestSerializer, responses={201: ForecastRunSerializer})
    def run_forecast(self, request: Request) -> Response:
        org = request.user.organization
        uploaded = request.FILES.get("file")
        sku = str(request.data.get("sku", "")).strip().upper()
        horizon = int(request.data.get("horizon_days", 14))

        if uploaded is not None:
            raw_df = pd.read_csv(io.BytesIO(uploaded.read()))
            MLDataset.objects.create(
                organization=org,
                name=uploaded.name,
                dataset_type="HISTORICAL_SALES",
                is_synthetic=False,
                row_count=len(raw_df),
                schema_columns=list(raw_df.columns),
                uploaded_by=request.user,
            )
        elif request.data.get("records"):
            raw_df = pd.DataFrame(request.data["records"])
        else:
            # Build historical sales series directly from SalesOrderItem records
            items_qs = (
                SalesOrderItem.objects.filter(sales_order__organization=org)
                .select_related("sales_order", "product")
                .order_by("sales_order__created_at")
            )
            if sku:
                items_qs = items_qs.filter(product__sku=sku)
            rows = [
                {
                    "date": item.sales_order.created_at.strftime("%Y-%m-%d"),
                    "sku": item.product.sku,
                    "quantity_sold": item.quantity,
                    "unit_price": float(item.unit_price),
                }
                for item in items_qs
            ]
            if not rows:
                return Response(
                    {"detail": "No historical sales records available. Upload a CSV or pass records."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            raw_df = pd.DataFrame(rows)

        if not sku and "sku" in raw_df.columns and len(raw_df):
            sku = str(raw_df["sku"].iloc[0]).strip().upper()

        try:
            cleaned, prep_report = preprocess_sales_data(raw_df, sku=sku or None)
            if len(cleaned) < 20:
                return Response(
                    {"detail": f"At least 20 cleaned daily observations required (found {len(cleaned)})."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            stat_res = forecast_statistical(cleaned, horizon=horizon)
            xgb_res = forecast_xgboost(cleaned, horizon=horizon)
            lstm_res = forecast_lstm(cleaned, horizon=horizon, lookback=5, epochs=12)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        metrics_summary = {
            "statistical": stat_res.metrics,
            "xgboost": xgb_res.metrics,
            "lstm": lstm_res.metrics,
        }
        # Select model with lowest holdout RMSE
        candidates = [
            ("statistical", stat_res.metrics["rmse"] or float("inf")),
            ("xgboost", xgb_res.metrics["rmse"] or float("inf")),
            ("lstm", lstm_res.metrics["rmse"] or float("inf")),
        ]
        best_model = min(candidates, key=lambda pair: pair[1])[0]

        forecast_series = [
            {
                "date": dt,
                "statistical": s_val,
                "xgboost": x_val,
                "lstm": l_val,
            }
            for dt, s_val, x_val, l_val in zip(
                stat_res.forecast_dates,
                stat_res.forecast_values,
                xgb_res.forecast_values,
                lstm_res.forecast_values,
                strict=True,
            )
        ]

        run = ForecastRun.objects.create(
            organization=org,
            sku=sku or "ALL",
            horizon_days=horizon,
            best_model=best_model,
            metrics_summary=metrics_summary,
            forecast_series=forecast_series,
            preprocessing_report=dataclasses.asdict(prep_report),
            created_by=request.user,
        )
        return Response(ForecastRunSerializer(run).data, status=status.HTTP_201_CREATED)


class MLDatasetViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    """List uploaded dataset metadata per organization."""

    queryset = MLDataset.objects.all()
    serializer_class = MLDatasetSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]

    @property
    def required_capability(self) -> str:
        return "analytics:read"
