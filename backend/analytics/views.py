"""Analytics & ML forecasting API views."""

from __future__ import annotations

import dataclasses
import io
from datetime import timedelta

import pandas as pd
from accounts.permissions import HasRolePermission
from config.upload_security import ALLOWED_TABULAR_EXTENSIONS, validate_uploaded_file
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from inventory.models import InventoryItem, MovementType, StockMovement
from orders.models import SalesOrderItem
from organizations.mixins import TenantHeaderPermission, TenantScopedMixin
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from analytics.models import ForecastRun, MLDataset
from analytics.reports import (
    generate_csv_report,
    generate_excel_report,
    generate_pdf_report,
)
from analytics.serializers import (
    ForecastRequestSerializer,
    ForecastRunSerializer,
    MLDatasetSerializer,
)
from analytics.services import (
    compute_centralized_overview,
    compute_financial_analytics,
    generate_executive_recommendations,
)
from ml.forecasting.lstm_model import forecast_lstm
from ml.forecasting.statistical import forecast_statistical
from ml.forecasting.xgboost_model import forecast_xgboost
from ml.inventory_optimization.risk import assess_inventory_risk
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
            safe_name = validate_uploaded_file(uploaded, allowed_extensions=ALLOWED_TABULAR_EXTENSIONS)
            if safe_name.lower().endswith(".xlsx"):
                raw_df = pd.read_excel(io.BytesIO(uploaded.read()))
            else:
                raw_df = pd.read_csv(io.BytesIO(uploaded.read()))
            MLDataset.objects.create(
                organization=org,
                name=safe_name,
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


class StockOptimizationView(APIView):
    """Compute AI inventory recommendations (EOQ, Safety Stock, Dynamic ROP, Risk) from live records."""

    permission_classes = [permissions.IsAuthenticated, TenantHeaderPermission, HasRolePermission]

    @property
    def required_capability(self) -> str:
        return "inventory:read"

    def get(self, request: Request) -> Response:
        org = request.user.organization
        if org is None:
            return Response({"results": [], "summary": {"total_skus": 0, "urgent_reorders": 0, "overstock_skus": 0}})

        service_level = float(request.query_params.get("service_level", 0.95))
        seasonality = float(request.query_params.get("seasonality_factor", 1.0))
        if not 0.5 <= service_level < 1.0:
            return Response({"detail": "service_level must be in [0.5, 1.0)."}, status=status.HTTP_400_BAD_REQUEST)
        if seasonality <= 0:
            return Response({"detail": "seasonality_factor must be positive."}, status=status.HTTP_400_BAD_REQUEST)

        since = timezone.now() - timedelta(days=30)
        sales_by_product = dict(
            SalesOrderItem.objects.filter(
                sales_order__organization=org,
                sales_order__created_at__gte=since,
            )
            .values_list("product_id")
            .annotate(total_qty=Sum("quantity"))
        )
        outflows_by_product = dict(
            StockMovement.objects.filter(
                organization=org,
                movement_type=MovementType.STOCK_OUT,
                created_at__gte=since,
            )
            .values_list("inventory_item__product_id")
            .annotate(total_qty=Sum("quantity_delta"))
        )

        items = (
            InventoryItem.objects.filter(organization=org)
            .select_related("product", "product__preferred_supplier")
            .order_by("product__sku", "warehouse_code")
        )

        recommendations = []
        urgent_count = 0
        standard_count = 0
        overstock_count = 0
        total_excess_cost = 0.0

        for item in items:
            product = item.product
            total_30d = float(sales_by_product.get(product.id) or abs(outflows_by_product.get(product.id) or 0))
            avg_daily = total_30d / 30.0
            demand_std = round(avg_daily * 0.25, 2) if avg_daily > 0 else 0.0
            lead_time = float(product.preferred_supplier.lead_time_days) if product.preferred_supplier else 7.0
            unit_cost = max(float(product.unit_cost), 1.0)

            assessment = assess_inventory_risk(
                sku=product.sku,
                current_net_stock=item.available_quantity,
                avg_daily_demand=avg_daily,
                demand_std=demand_std,
                avg_lead_time_days=lead_time,
                lead_time_std_days=max(0.5, lead_time * 0.15),
                unit_cost=unit_cost,
                service_level=service_level,
                seasonality_factor=seasonality,
            )
            if assessment.recommended_action == "REORDER_URGENT":
                urgent_count += 1
            elif assessment.recommended_action == "REORDER_STANDARD":
                standard_count += 1
            if assessment.overstock_risk_tier in {"HIGH", "MEDIUM"}:
                overstock_count += 1
            total_excess_cost += assessment.estimated_excess_annual_holding_cost

            row = dataclasses.asdict(assessment)
            row["product_id"] = str(product.id)
            row["product_name"] = product.name
            row["warehouse_code"] = item.warehouse_code
            row["configured_reorder_level"] = item.reorder_level
            row["demand_source"] = (
                "sales_orders_30d"
                if product.id in sales_by_product
                else ("stock_out_30d" if product.id in outflows_by_product else "no_recent_outflow")
            )
            recommendations.append(row)

        return Response(
            {
                "summary": {
                    "total_skus": len(recommendations),
                    "urgent_reorders": urgent_count,
                    "standard_reorders": standard_count,
                    "overstock_skus": overstock_count,
                    "total_excess_annual_holding_cost": round(total_excess_cost, 2),
                    "service_level": service_level,
                    "seasonality_factor": seasonality,
                },
                "results": recommendations,
            }
        )

    def post(self, request: Request) -> Response:
        try:
            assessment = assess_inventory_risk(
                sku=str(request.data.get("sku", "CUSTOM-SKU")),
                current_net_stock=int(request.data.get("current_net_stock", 0)),
                avg_daily_demand=float(request.data.get("avg_daily_demand", 10.0)),
                demand_std=float(request.data.get("demand_std", 2.5)),
                avg_lead_time_days=float(request.data.get("avg_lead_time_days", 7.0)),
                lead_time_std_days=float(request.data.get("lead_time_std_days", 1.0)),
                unit_cost=float(request.data.get("unit_cost", 20.0)),
                ordering_cost=float(request.data.get("ordering_cost", 50.0)),
                holding_rate=float(request.data.get("holding_rate", 0.2)),
                service_level=float(request.data.get("service_level", 0.95)),
                seasonality_factor=float(request.data.get("seasonality_factor", 1.0)),
                trend_multiplier=float(request.data.get("trend_multiplier", 1.0)),
            )
        except (TypeError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(dataclasses.asdict(assessment))


class BusinessAnalyticsOverviewView(APIView):
    """Centralized cross-module operational KPI overview per tenant."""

    permission_classes = [permissions.IsAuthenticated, TenantHeaderPermission, HasRolePermission]

    @property
    def required_capability(self) -> str:
        return "analytics:read"

    def get(self, request: Request) -> Response:
        org = request.user.organization
        if org is None:
            return Response({"detail": "Organization required."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(compute_centralized_overview(org))


class FinancialAnalyticsView(APIView):
    """Revenue, refunds, COGS, procurement, and fleet/freight cost analytics."""

    permission_classes = [permissions.IsAuthenticated, TenantHeaderPermission, HasRolePermission]

    @property
    def required_capability(self) -> str:
        return "analytics:read"

    def get(self, request: Request) -> Response:
        org = request.user.organization
        if org is None:
            return Response({"detail": "Organization required."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(compute_financial_analytics(org))


class ExportReportView(APIView):
    """Download multi-domain KPI & financial executive report in PDF, XLSX, or CSV."""

    permission_classes = [permissions.IsAuthenticated, TenantHeaderPermission, HasRolePermission]

    @property
    def required_capability(self) -> str:
        return "analytics:read"

    def get(self, request: Request) -> HttpResponse | Response:
        org = request.user.organization
        if org is None:
            return Response({"detail": "Organization required."}, status=status.HTTP_400_BAD_REQUEST)

        file_format = str(request.query_params.get("file_format", "csv")).lower()
        if file_format == "pdf":
            payload = generate_pdf_report(org)
            resp = HttpResponse(payload, content_type="application/pdf")
            resp["Content-Disposition"] = 'attachment; filename="logistiq_executive_report.pdf"'
            return resp
        if file_format in {"xlsx", "excel"}:
            payload = generate_excel_report(org)
            resp = HttpResponse(
                payload,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = 'attachment; filename="logistiq_executive_report.xlsx"'
            return resp
        if file_format == "csv":
            payload = generate_csv_report(org)
            resp = HttpResponse(payload, content_type="text/csv")
            resp["Content-Disposition"] = 'attachment; filename="logistiq_executive_report.csv"'
            return resp
        return Response(
            {"detail": "Unsupported file_format. Choose 'pdf', 'xlsx', or 'csv'."},
            status=status.HTTP_400_BAD_REQUEST,
        )


class RecommendationAssistantView(APIView):
    """Data-driven supply-chain recommendation assistant backed by live DB records."""

    permission_classes = [permissions.IsAuthenticated, TenantHeaderPermission, HasRolePermission]

    @property
    def required_capability(self) -> str:
        return "analytics:read"

    def get(self, request: Request) -> Response:
        org = request.user.organization
        if org is None:
            return Response({"detail": "Organization required."}, status=status.HTTP_400_BAD_REQUEST)
        q = str(request.query_params.get("q", ""))
        return Response(generate_executive_recommendations(org, topic_query=q))
