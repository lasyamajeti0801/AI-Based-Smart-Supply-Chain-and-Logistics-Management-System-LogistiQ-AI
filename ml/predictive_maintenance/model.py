"""Predictive vehicle maintenance classifier trained on mileage, age, breakdowns, and sensor data."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

FEATURE_COLUMNS = [
    "odometer_km",
    "km_since_last_service",
    "vehicle_age_years",
    "breakdown_count",
    "avg_engine_temp_c",
    "vibration_index",
]


@dataclass
class VehicleTelemetry:
    vehicle_id: str
    registration_number: str
    odometer_km: float
    km_since_last_service: float
    vehicle_age_years: float
    breakdown_count: int
    avg_engine_temp_c: float
    vibration_index: float


@dataclass
class MaintenancePrediction:
    vehicle_id: str
    registration_number: str
    failure_probability: float
    risk_tier: str  # HIGH, MEDIUM, LOW
    recommended_action: str
    recommended_service_window_days: int
    confidence: float
    model_basis: str
    limitations: str
    top_risk_factors: list[dict[str, float | str]]


def _build_bootstrap_training_frame(seed: int = 42) -> pd.DataFrame:
    """Labeled synthetic telemetry dataset used only when org breakdown history is sparse."""
    rng = np.random.default_rng(seed)
    n = 180
    odo = rng.uniform(5000, 260000, size=n)
    since_svc = rng.uniform(500, 25000, size=n)
    age = rng.uniform(0.5, 11.0, size=n)
    breakdowns = rng.poisson(0.7, size=n)
    temp = rng.normal(90.0, 7.5, size=n)
    vib = rng.uniform(0.08, 0.95, size=n)

    risk_score = (
        0.000004 * odo
        + 0.00008 * since_svc
        + 0.07 * age
        + 0.35 * breakdowns
        + 0.04 * np.maximum(0.0, temp - 93.0)
        + 1.3 * vib
    )
    prob = 1.0 / (1.0 + np.exp(-(risk_score - 2.35)))
    target = (prob > 0.5).astype(int)

    return pd.DataFrame(
        {
            "odometer_km": odo,
            "km_since_last_service": since_svc,
            "vehicle_age_years": age,
            "breakdown_count": breakdowns,
            "avg_engine_temp_c": temp,
            "vibration_index": vib,
            "requires_maintenance": target,
        }
    )


def predict_vehicle_maintenance(
    vehicles: list[VehicleTelemetry],
    *,
    historical_records: pd.DataFrame | None = None,
    seed: int = 42,
) -> list[MaintenancePrediction]:
    """Train RandomForest maintenance predictor and evaluate current fleet vehicles."""
    if not vehicles:
        return []

    using_historical = (
        historical_records is not None
        and len(historical_records) >= 25
        and "requires_maintenance" in historical_records.columns
        and historical_records["requires_maintenance"].nunique() >= 2
    )

    if using_historical and historical_records is not None:
        train_df = historical_records.copy()
        model_basis = f"historical_fleet_records (n={len(train_df)})"
        confidence = min(0.95, 0.72 + len(train_df) * 0.002)
        limitations = "Predictions reflect historical service intervals and sensor logs recorded in the tenant fleet."
    else:
        train_df = _build_bootstrap_training_frame(seed=seed)
        model_basis = "synthetic_bootstrap_calibration (insufficient labeled breakdown history <25 rows)"
        confidence = 0.68
        limitations = (
            "Limited organization breakdown logs (<25 labeled observations); "
            "calibrated using clearly labeled synthetic baseline priors until more maintenance outcomes accrue."
        )

    X_train = train_df[FEATURE_COLUMNS].astype(float)
    y_train = train_df["requires_maintenance"].astype(int)

    clf = RandomForestClassifier(n_estimators=100, max_depth=6, random_state=seed)
    clf.fit(X_train, y_train)

    importances = dict(zip(FEATURE_COLUMNS, clf.feature_importances_, strict=True))

    inference_df = pd.DataFrame(
        [
            {
                "odometer_km": v.odometer_km,
                "km_since_last_service": v.km_since_last_service,
                "vehicle_age_years": v.vehicle_age_years,
                "breakdown_count": v.breakdown_count,
                "avg_engine_temp_c": v.avg_engine_temp_c,
                "vibration_index": v.vibration_index,
            }
            for v in vehicles
        ]
    )

    probs = clf.predict_proba(inference_df[FEATURE_COLUMNS].astype(float))[:, 1]
    results: list[MaintenancePrediction] = []
    for v, p in zip(vehicles, probs, strict=True):
        p_val = round(float(p), 4)
        if p_val >= 0.65:
            tier = "HIGH"
            window_days = 3
            action = f"Schedule immediate diagnostic & preventive overhaul for {v.registration_number} within 3 days."
        elif p_val >= 0.35:
            tier = "MEDIUM"
            window_days = 14
            action = f"Plan routine service inspection within 14 days ({v.km_since_last_service:.0f} km since last check)."
        else:
            tier = "LOW"
            window_days = 45
            action = "No urgent fault detected; maintain normal 45-day telemetry monitoring."

        ranked_factors = sorted(
            [
                {"feature": feat, "importance": round(float(imp), 4)}
                for feat, imp in importances.items()
            ],
            key=lambda d: float(d["importance"]),
            reverse=True,
        )[:3]

        results.append(
            MaintenancePrediction(
                vehicle_id=v.vehicle_id,
                registration_number=v.registration_number,
                failure_probability=p_val,
                risk_tier=tier,
                recommended_action=action,
                recommended_service_window_days=window_days,
                confidence=round(confidence, 2),
                model_basis=model_basis,
                limitations=limitations,
                top_risk_factors=ranked_factors,
            )
        )
    return results
