"""Isolation Forest anomaly detection for supplier purchase order & invoice transactions."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

ANOMALY_FEATURES = [
    "order_amount",
    "invoice_variance_pct",
    "delay_days",
    "quantity_variance_pct",
]


@dataclass
class SupplierTransactionInput:
    transaction_id: str
    supplier_id: str
    order_amount: float
    invoice_variance_pct: float
    delay_days: float
    quantity_variance_pct: float = 0.0


@dataclass
class TransactionAnomalyResult:
    transaction_id: str
    supplier_id: str
    is_anomaly: bool
    anomaly_score: float
    severity: str  # HIGH, MEDIUM, NORMAL
    reason: str


def detect_supplier_anomalies(
    transactions: list[SupplierTransactionInput],
    *,
    contamination: float = 0.12,
    seed: int = 42,
) -> list[TransactionAnomalyResult]:
    """Identify abnormal supplier PO/invoice events via Isolation Forest."""
    if not transactions:
        return []

    df = pd.DataFrame(
        [
            {
                "transaction_id": t.transaction_id,
                "supplier_id": t.supplier_id,
                "order_amount": float(t.order_amount),
                "invoice_variance_pct": float(t.invoice_variance_pct),
                "delay_days": float(max(0.0, t.delay_days)),
                "quantity_variance_pct": float(abs(t.quantity_variance_pct)),
            }
            for t in transactions
        ]
    )

    X_live = df[ANOMALY_FEATURES].astype(float)
    if len(X_live) < 10:
        # When tenant history has few transactions, supplement fit with median baseline jitter
        medians = X_live.median().to_numpy()
        rng = np.random.default_rng(seed)
        baseline = np.tile(medians, (24, 1)) * rng.uniform(0.85, 1.15, size=(24, len(ANOMALY_FEATURES)))
        fit_matrix = np.vstack([X_live.to_numpy(), baseline])
    else:
        fit_matrix = X_live.to_numpy()

    model = IsolationForest(
        n_estimators=120,
        contamination=min(0.45, max(0.02, contamination)),
        random_state=seed,
    )
    model.fit(fit_matrix)

    raw_preds = model.predict(X_live.to_numpy())  # -1 = anomaly, 1 = normal
    scores = model.decision_function(X_live.to_numpy())  # lower -> more anomalous

    results: list[TransactionAnomalyResult] = []
    for idx, row in df.iterrows():
        pred = int(raw_preds[idx])
        score = round(float(scores[idx]), 4)
        rule_extreme = (
            row["invoice_variance_pct"] >= 10.0
            or row["delay_days"] >= 7.0
            or row["quantity_variance_pct"] >= 20.0
        )
        is_anom = pred == -1 or rule_extreme
        if is_anom and (score < -0.08 or row["invoice_variance_pct"] >= 10.0 or row["delay_days"] >= 7.0):
            severity = "HIGH"
        elif is_anom:
            severity = "MEDIUM"
        else:
            severity = "NORMAL"

        reasons: list[str] = []
        if row["invoice_variance_pct"] >= 5.0:
            reasons.append(f"invoice discrepancy {row['invoice_variance_pct']:.1f}%")
        if row["delay_days"] >= 3.0:
            reasons.append(f"delivery delay {row['delay_days']:.1f}d")
        if row["quantity_variance_pct"] >= 10.0:
            reasons.append(f"qty variance {row['quantity_variance_pct']:.1f}%")
        if is_anom and not reasons:
            reasons.append("outlier order amount/pattern vs peer baseline")

        results.append(
            TransactionAnomalyResult(
                transaction_id=str(row["transaction_id"]),
                supplier_id=str(row["supplier_id"]),
                is_anomaly=is_anom,
                anomaly_score=score,
                severity=severity,
                reason="; ".join(reasons) if reasons else "Within normal operating thresholds",
            )
        )
    return results
