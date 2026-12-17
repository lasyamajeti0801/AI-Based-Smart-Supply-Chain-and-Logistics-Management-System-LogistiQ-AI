"""Tests for supplier risk features, classifier, anomaly detector, and SHAP."""

import pytest

from ml.supplier_risk.anomaly import SupplierTransactionInput, detect_supplier_anomalies
from ml.supplier_risk.classifier import classify_supplier_risk
from ml.supplier_risk.explain import explain_supplier_risk
from ml.supplier_risk.features import (
    RISK_FEATURE_COLUMNS,
    SupplierPerformanceInput,
    build_supplier_feature_matrix,
)


def sample_suppliers() -> list[SupplierPerformanceInput]:
    return [
        SupplierPerformanceInput(
            supplier_id="sup-safe",
            supplier_name="Reliable Steel Co",
            on_time_delivery_rate=97.5,
            quality_score=96.0,
            fulfillment_rate=98.0,
            reliability_score=97.0,
            avg_delay_days=0.3,
            lead_time_days=5.0,
            invoice_discrepancy_pct=0.2,
            order_volume=42,
        ),
        SupplierPerformanceInput(
            supplier_id="sup-risky",
            supplier_name="Delayed Imports Ltd",
            on_time_delivery_rate=61.0,
            quality_score=68.0,
            fulfillment_rate=70.0,
            reliability_score=64.0,
            avg_delay_days=6.5,
            lead_time_days=18.0,
            invoice_discrepancy_pct=7.5,
            order_volume=28,
        ),
    ]


def test_build_supplier_feature_matrix() -> None:
    df = build_supplier_feature_matrix(sample_suppliers())
    assert len(df) == 2
    for col in RISK_FEATURE_COLUMNS:
        assert col in df.columns
    assert df.loc[0, "composite_health_index"] > df.loc[1, "composite_health_index"]

    with pytest.raises(ValueError):
        build_supplier_feature_matrix([])


def test_random_forest_supplier_risk_classifier() -> None:
    report = classify_supplier_risk(sample_suppliers())
    assert len(report.predictions) == 2
    safe_pred, risky_pred = report.predictions
    assert risky_pred.high_risk_probability > safe_pred.high_risk_probability
    assert risky_pred.risk_tier == "HIGH"
    assert safe_pred.risk_tier == "LOW"
    assert float(report.evaluation_metrics["roc_auc"]) > 0.8


def test_isolation_forest_flags_anomalous_supplier_invoice() -> None:
    txs = [
        SupplierTransactionInput(f"PO-{i}", "sup-1", 1200.0 + i * 25.0, 0.5, 0.5, 0.0)
        for i in range(12)
    ]
    txs.append(
        SupplierTransactionInput("PO-SPIKE", "sup-2", 9500.0, 24.0, 11.0, 35.0)
    )
    results = detect_supplier_anomalies(txs)
    flagged = [r for r in results if r.is_anomaly]
    assert any(r.transaction_id == "PO-SPIKE" and r.severity == "HIGH" for r in flagged)


def test_shap_explains_supplier_risk_drivers() -> None:
    report = classify_supplier_risk(sample_suppliers())
    explanations = explain_supplier_risk(report)
    assert len(explanations) == 2
    risky_exp = explanations[1]
    assert risky_exp.supplier_id == "sup-risky"
    assert len(risky_exp.attributions) == len(RISK_FEATURE_COLUMNS)
    # Drivers are ordered by absolute magnitude and include explicit direction
    assert abs(risky_exp.attributions[0].shap_impact) >= abs(risky_exp.attributions[-1].shap_impact)
    assert risky_exp.attributions[0].direction in {"INCREASES_RISK", "REDUCES_RISK"}



