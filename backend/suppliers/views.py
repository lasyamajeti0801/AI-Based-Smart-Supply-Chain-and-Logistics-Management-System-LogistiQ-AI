"""Supplier registration and CRUD ViewSets."""

import dataclasses
from datetime import timedelta

from accounts.permissions import HasRolePermission
from django.db.models import Avg
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from organizations.mixins import TenantScopedMixin
from procurement.models import PurchaseOrder, SupplierInvoice
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from ml.supplier_risk.anomaly import SupplierTransactionInput, detect_supplier_anomalies
from ml.supplier_risk.classifier import classify_supplier_risk
from ml.supplier_risk.explain import explain_supplier_risk
from ml.supplier_risk.features import SupplierPerformanceInput
from suppliers.models import (
    ContractStatus,
    Supplier,
    SupplierContract,
    SupplierScorecard,
    SupplierStatus,
)
from suppliers.serializers import (
    SupplierContractSerializer,
    SupplierRegistrationSerializer,
    SupplierScorecardSerializer,
    SupplierSerializer,
)


class SupplierViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Multi-tenant CRUD and onboarding endpoints for suppliers."""

    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["status", "country"]
    search_fields = ["name", "code", "contact_email", "contact_name"]
    ordering_fields = ["name", "reliability_score", "lead_time_days", "created_at"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "suppliers:read"
        return "suppliers:write"

    @action(detail=False, methods=["post"], url_path="register")
    @extend_schema(request=SupplierRegistrationSerializer, responses={201: SupplierSerializer})
    def register(self, request: Request) -> Response:
        serializer = SupplierRegistrationSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        supplier = serializer.save(organization=request.user.organization)
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request: Request, pk=None) -> Response:
        supplier = self.get_object()
        supplier.status = SupplierStatus.ACTIVE
        supplier.save(update_fields=["status", "updated_at"])
        return Response(SupplierSerializer(supplier).data)

    @action(detail=True, methods=["get"], url_path="performance")
    def performance(self, request: Request, pk=None) -> Response:
        supplier = self.get_object()
        scorecards = supplier.scorecards.order_by("-evaluated_at")
        avg_score = scorecards.aggregate(avg=Avg("composite_score"))["avg"]
        return Response(
            {
                "supplier_id": str(supplier.id),
                "supplier_name": supplier.name,
                "reliability_score": supplier.reliability_score,
                "average_composite_score": round(avg_score, 2) if avg_score is not None else None,
                "contract_count": supplier.contracts.count(),
                "scorecards": SupplierScorecardSerializer(scorecards[:12], many=True).data,
            }
        )

    @action(detail=False, methods=["get"], url_path="risk-analysis")
    def risk_analysis(self, request: Request) -> Response:
        org = request.user.organization
        suppliers = list(self.get_queryset().prefetch_related("scorecards", "purchase_orders"))
        if not suppliers:
            return Response(
                {
                    "evaluation_metrics": {},
                    "suppliers": [],
                    "anomalies": [],
                }
            )

        invoices_by_supplier: dict[str, list[float]] = {}
        po_inputs: list[SupplierTransactionInput] = []
        for inv in SupplierInvoice.objects.filter(organization=org).select_related("purchase_order"):
            sup_id = str(inv.purchase_order.supplier_id)
            inv_amt = float(inv.invoice_amount or 0)
            var_pct = (abs(float(inv.variance_amount or 0)) / inv_amt * 100.0) if inv_amt > 0 else 0.0
            invoices_by_supplier.setdefault(sup_id, []).append(var_pct)
            po_inputs.append(
                SupplierTransactionInput(
                    transaction_id=inv.invoice_number,
                    supplier_id=sup_id,
                    order_amount=inv_amt,
                    invoice_variance_pct=round(var_pct, 2),
                    delay_days=0.0,
                )
            )
        if not po_inputs:
            for po in PurchaseOrder.objects.filter(organization=org):
                po_inputs.append(
                    SupplierTransactionInput(
                        transaction_id=po.po_number,
                        supplier_id=str(po.supplier_id),
                        order_amount=float(po.total_amount),
                        invoice_variance_pct=0.0,
                        delay_days=0.0,
                    )
                )

        inputs: list[SupplierPerformanceInput] = []
        for sup in suppliers:
            cards = list(sup.scorecards.all())
            if cards:
                on_time = sum(c.on_time_delivery_rate for c in cards) / len(cards)
                quality = sum(c.quality_acceptance_rate for c in cards) / len(cards)
                fulfill = sum(c.fulfillment_rate for c in cards) / len(cards)
            else:
                on_time = sup.reliability_score
                quality = sup.reliability_score
                fulfill = sup.reliability_score

            est_delay = max(0.0, (100.0 - on_time) * 0.12)
            var_list = invoices_by_supplier.get(str(sup.id), [])
            avg_var = sum(var_list) / len(var_list) if var_list else 0.0
            inputs.append(
                SupplierPerformanceInput(
                    supplier_id=str(sup.id),
                    supplier_name=sup.name,
                    on_time_delivery_rate=round(on_time, 2),
                    quality_score=round(quality, 2),
                    fulfillment_rate=round(fulfill, 2),
                    reliability_score=round(sup.reliability_score, 2),
                    avg_delay_days=round(est_delay, 2),
                    lead_time_days=float(sup.lead_time_days),
                    invoice_discrepancy_pct=round(avg_var, 2),
                    order_volume=sup.purchase_orders.count(),
                )
            )

        clf_report = classify_supplier_risk(inputs)
        explanations = explain_supplier_risk(clf_report)
        anomalies = detect_supplier_anomalies(po_inputs) if po_inputs else []

        return Response(
            {
                "evaluation_metrics": clf_report.evaluation_metrics,
                "suppliers": [
                    {
                        "supplier_id": exp.supplier_id,
                        "supplier_name": exp.supplier_name,
                        "high_risk_probability": exp.high_risk_probability,
                        "risk_tier": exp.risk_tier,
                        "base_value": exp.base_value,
                        "attributions": [dataclasses.asdict(a) for a in exp.attributions],
                    }
                    for exp in explanations
                ],
                "anomalies": [dataclasses.asdict(a) for a in anomalies],
            }
        )


class SupplierContractViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Manage supplier contracts and uploaded compliance documents."""

    queryset = SupplierContract.objects.select_related("supplier").all()
    serializer_class = SupplierContractSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["supplier", "status"]
    search_fields = ["contract_number", "title", "supplier__name"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "suppliers:read"
        return "suppliers:write"

    def perform_create(self, serializer) -> None:
        serializer.save(
            organization=self.request.user.organization,
            uploaded_by=self.request.user,
        )

    @action(detail=False, methods=["get"], url_path="expiring")
    def expiring(self, request: Request) -> Response:
        today = timezone.now().date()
        horizon = today + timedelta(days=30)
        qs = self.get_queryset().filter(
            status=ContractStatus.ACTIVE,
            end_date__gte=today,
            end_date__lte=horizon,
        )
        return Response(SupplierContractSerializer(qs, many=True).data)


class SupplierScorecardViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    """Evaluate supplier KPIs and synchronize supplier reliability scores."""

    queryset = SupplierScorecard.objects.select_related("supplier").all()
    serializer_class = SupplierScorecardSerializer
    permission_classes = [permissions.IsAuthenticated, HasRolePermission]
    filterset_fields = ["supplier", "period_label"]

    @property
    def required_capability(self) -> str:
        if self.request.method in permissions.SAFE_METHODS:
            return "suppliers:read"
        return "suppliers:write"

    def perform_create(self, serializer) -> None:
        scorecard = serializer.save(organization=self.request.user.organization)
        avg = scorecard.supplier.scorecards.aggregate(avg=Avg("composite_score"))["avg"]
        if avg is not None:
            scorecard.supplier.reliability_score = round(avg, 2)
            scorecard.supplier.save(update_fields=["reliability_score", "updated_at"])
