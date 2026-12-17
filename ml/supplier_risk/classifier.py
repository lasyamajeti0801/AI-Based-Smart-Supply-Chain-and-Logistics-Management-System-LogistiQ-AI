"""Random Forest supplier risk classifier with stratified validation metrics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split

from ml.supplier_risk.features import (
    RISK_FEATURE_COLUMNS,
    SupplierPerformanceInput,
    build_supplier_feature_matrix,
)


@dataclass
class SupplierRiskPrediction:
    supplier_id: str
    supplier_name: str
    high_risk_probability: float
    risk_tier: str  # HIGH, MEDIUM, LOW
    composite_health_index: float
    model_basis: str


@dataclass
class ClassifierEvaluationReport:
    model: RandomForestClassifier
    feature_matrix: pd.DataFrame
    predictions: list[SupplierRiskPrediction]
    evaluation_metrics: dict[str, float | str]


def _bootstrap_supplier_dataset(seed: int = 42) -> pd.DataFrame:
    """Labeled synthetic supplier dataset used only when historical labeled data <25 rows."""
    rng = np.random.default_rng(seed)
    n = 200
    on_time = rng.uniform(52, 99.5, size=n)
    quality = rng.uniform(55, 99.5, size=n)
    fulfill = rng.uniform(58, 99.5, size=n)
    reliability = 0.4 * on_time + 0.35 * quality + 0.25 * fulfill + rng.normal(0, 2.5, size=n)
    reliability = np.clip(reliability, 40, 100)
    avg_delay = np.clip((100 - on_time) * 0.18 + rng.normal(0, 0.8, size=n), 0, 15)
    lead_time = rng.uniform(2, 25, size=n)
    discrepancy = np.clip((100 - quality) * 0.15 + rng.exponential(0.8, size=n), 0, 18)
    volume = rng.integers(5, 120, size=n)

    risk_logit = (
        -0.08 * (on_time - 82.0)
        - 0.06 * (quality - 82.0)
        - 0.05 * (fulfill - 84.0)
        + 0.35 * (avg_delay - 2.5)
        + 0.22 * (discrepancy - 2.0)
    )
    prob = 1.0 / (1.0 + np.exp(-risk_logit))
    label = (prob > 0.5).astype(int)

    return pd.DataFrame(
        {
            "on_time_delivery_rate": on_time,
            "quality_score": quality,
            "fulfillment_rate": fulfill,
            "reliability_score": reliability,
            "avg_delay_days": avg_delay,
            "lead_time_days": lead_time,
            "invoice_discrepancy_pct": discrepancy,
            "order_volume": volume,
            "is_high_risk": label,
        }
    )


def classify_supplier_risk(
    suppliers: list[SupplierPerformanceInput],
    *,
    labeled_history: pd.DataFrame | None = None,
    seed: int = 42,
) -> ClassifierEvaluationReport:
    """Fit a Random Forest classifier, evaluate holdout metrics, and score suppliers."""
    feature_df = build_supplier_feature_matrix(suppliers)

    has_labeled = (
        labeled_history is not None
        and len(labeled_history) >= 25
        and "is_high_risk" in labeled_history.columns
        and labeled_history["is_high_risk"].nunique() >= 2
    )

    if has_labeled and labeled_history is not None:
        train_df = labeled_history.copy()
        basis = f"historical_supplier_outcomes (n={len(train_df)})"
    else:
        train_df = _bootstrap_supplier_dataset(seed=seed)
        basis = "synthetic_prior_calibration (insufficient labeled supplier defaults)"

    X = train_df[RISK_FEATURE_COLUMNS].astype(float)
    y = train_df["is_high_risk"].astype(int)

    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.25, random_state=seed, stratify=y
    )

    clf = RandomForestClassifier(n_estimators=120, max_depth=7, random_state=seed)
    clf.fit(X_train, y_train)

    val_pred = clf.predict(X_val)
    val_prob = clf.predict_proba(X_val)[:, 1]
    metrics: dict[str, float | str] = {
        "model": "RandomForestClassifier",
        "model_basis": basis,
        "accuracy": round(float(accuracy_score(y_val, val_pred)), 4),
        "precision": round(float(precision_score(y_val, val_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_val, val_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_val, val_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_val, val_prob)), 4),
        "validation_samples": int(len(X_val)),
    }

    # Refit on full available training corpus before live scoring
    clf.fit(X, y)
    probs = clf.predict_proba(feature_df[RISK_FEATURE_COLUMNS].astype(float))[:, 1]

    preds: list[SupplierRiskPrediction] = []
    for idx, p in enumerate(probs):
        p_val = round(float(p), 4)
        tier = "HIGH" if p_val >= 0.6 else ("MEDIUM" if p_val >= 0.3 else "LOW")
        preds.append(
            SupplierRiskPrediction(
                supplier_id=str(feature_df.loc[idx, "supplier_id"]),
                supplier_name=str(feature_df.loc[idx, "supplier_name"]),
                high_risk_probability=p_val,
                risk_tier=tier,
                composite_health_index=float(feature_df.loc[idx, "composite_health_index"]),
                model_basis=basis,
            )
        )

    return ClassifierEvaluationReport(
        model=clf,
        feature_matrix=feature_df,
        predictions=preds,
        evaluation_metrics=metrics,
    )
