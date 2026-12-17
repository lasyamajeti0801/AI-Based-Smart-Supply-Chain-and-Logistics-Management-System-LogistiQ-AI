"""SHAP TreeExplainer feature attributions for supplier risk predictions."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shap

from ml.supplier_risk.classifier import ClassifierEvaluationReport
from ml.supplier_risk.features import RISK_FEATURE_COLUMNS


@dataclass
class ShapFeatureAttribution:
    feature: str
    value: float
    shap_impact: float
    direction: str  # INCREASES_RISK, REDUCES_RISK


@dataclass
class SupplierRiskExplanation:
    supplier_id: str
    supplier_name: str
    base_value: float
    high_risk_probability: float
    risk_tier: str
    attributions: list[ShapFeatureAttribution]


def explain_supplier_risk(report: ClassifierEvaluationReport) -> list[SupplierRiskExplanation]:
    """Generate per-supplier SHAP TreeExplainer attributions for the fitted Random Forest."""
    X = report.feature_matrix[RISK_FEATURE_COLUMNS].astype(float)
    explainer = shap.TreeExplainer(report.model)
    raw_shap = explainer.shap_values(X)

    # Support both legacy list [class0, class1] and 3D ndarray (n_samples, n_features, 2)
    if isinstance(raw_shap, list):
        class1_shap = np.asarray(raw_shap[1], dtype=float)
    else:
        arr = np.asarray(raw_shap, dtype=float)
        if arr.ndim == 3:
            class1_shap = arr[:, :, 1]
        else:
            class1_shap = arr

    expected = explainer.expected_value
    if isinstance(expected, (list, np.ndarray)):
        expected_arr = np.asarray(expected, dtype=float).ravel()
        base_val = float(expected_arr[1] if len(expected_arr) > 1 else expected_arr[0])
    else:
        base_val = float(expected)

    explanations: list[SupplierRiskExplanation] = []
    for idx, pred in enumerate(report.predictions):
        row_vals = X.iloc[idx]
        row_shap = class1_shap[idx]
        attrs = [
            ShapFeatureAttribution(
                feature=feat,
                value=round(float(row_vals[feat]), 2),
                shap_impact=round(float(row_shap[f_idx]), 4),
                direction="INCREASES_RISK" if float(row_shap[f_idx]) >= 0 else "REDUCES_RISK",
            )
            for f_idx, feat in enumerate(RISK_FEATURE_COLUMNS)
        ]
        attrs.sort(key=lambda a: abs(a.shap_impact), reverse=True)
        explanations.append(
            SupplierRiskExplanation(
                supplier_id=pred.supplier_id,
                supplier_name=pred.supplier_name,
                base_value=round(base_val, 4),
                high_risk_probability=pred.high_risk_probability,
                risk_tier=pred.risk_tier,
                attributions=attrs,
            )
        )
    return explanations
