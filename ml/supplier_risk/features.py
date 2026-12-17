"""Feature engineering pipeline for supplier delivery delay, quality, and fulfillment risk."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

RISK_FEATURE_COLUMNS = [
    "on_time_delivery_rate",
    "quality_score",
    "fulfillment_rate",
    "reliability_score",
    "avg_delay_days",
    "lead_time_days",
    "invoice_discrepancy_pct",
    "order_volume",
]


@dataclass
class SupplierPerformanceInput:
    supplier_id: str
    supplier_name: str
    on_time_delivery_rate: float  # 0..100
    quality_score: float  # 0..100
    fulfillment_rate: float  # 0..100
    reliability_score: float  # 0..100
    avg_delay_days: float
    lead_time_days: float
    invoice_discrepancy_pct: float = 0.0
    order_volume: int = 1


def build_supplier_feature_matrix(
    records: list[SupplierPerformanceInput],
) -> pd.DataFrame:
    """Transform normalized supplier KPIs into a clean ML feature matrix."""
    if not records:
        raise ValueError("At least one supplier performance record is required.")

    rows = []
    for rec in records:
        rows.append(
            {
                "supplier_id": rec.supplier_id,
                "supplier_name": rec.supplier_name,
                "on_time_delivery_rate": float(min(100.0, max(0.0, rec.on_time_delivery_rate))),
                "quality_score": float(min(100.0, max(0.0, rec.quality_score))),
                "fulfillment_rate": float(min(100.0, max(0.0, rec.fulfillment_rate))),
                "reliability_score": float(min(100.0, max(0.0, rec.reliability_score))),
                "avg_delay_days": float(max(0.0, rec.avg_delay_days)),
                "lead_time_days": float(max(1.0, rec.lead_time_days)),
                "invoice_discrepancy_pct": float(max(0.0, rec.invoice_discrepancy_pct)),
                "order_volume": int(max(0, rec.order_volume)),
            }
        )

    df = pd.DataFrame(rows)
    df["composite_health_index"] = (
        0.30 * df["on_time_delivery_rate"]
        + 0.25 * df["quality_score"]
        + 0.25 * df["fulfillment_rate"]
        + 0.20 * df["reliability_score"]
        - 2.0 * df["avg_delay_days"]
        - 1.5 * df["invoice_discrepancy_pct"]
    ).round(2)
    return df
