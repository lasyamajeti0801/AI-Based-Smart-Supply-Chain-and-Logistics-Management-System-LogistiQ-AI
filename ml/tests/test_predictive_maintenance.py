"""Tests for predictive vehicle maintenance classifier."""

import pandas as pd

from ml.predictive_maintenance.model import VehicleTelemetry, predict_vehicle_maintenance


def test_predictive_maintenance_distinguishes_worn_vs_new_vehicle() -> None:
    vehicles = [
        VehicleTelemetry(
            vehicle_id="v-high",
            registration_number="OLD-99",
            odometer_km=210000.0,
            km_since_last_service=19500.0,
            vehicle_age_years=8.5,
            breakdown_count=4,
            avg_engine_temp_c=103.5,
            vibration_index=0.82,
        ),
        VehicleTelemetry(
            vehicle_id="v-low",
            registration_number="NEW-01",
            odometer_km=12000.0,
            km_since_last_service=1800.0,
            vehicle_age_years=0.8,
            breakdown_count=0,
            avg_engine_temp_c=86.0,
            vibration_index=0.14,
        ),
    ]
    preds = predict_vehicle_maintenance(vehicles)
    assert len(preds) == 2
    high_pred, low_pred = preds
    assert high_pred.failure_probability > low_pred.failure_probability
    assert high_pred.risk_tier == "HIGH"
    assert low_pred.risk_tier == "LOW"
    assert "synthetic_bootstrap_calibration" in high_pred.model_basis


def test_predictive_maintenance_accepts_labeled_historical_data() -> None:
    rows = []
    for i in range(40):
        worn = i >= 20
        rows.append(
            {
                "odometer_km": 190000.0 if worn else 20000.0,
                "km_since_last_service": 16000.0 if worn else 2000.0,
                "vehicle_age_years": 7.0 if worn else 1.5,
                "breakdown_count": 3 if worn else 0,
                "avg_engine_temp_c": 102.0 if worn else 85.0,
                "vibration_index": 0.78 if worn else 0.15,
                "requires_maintenance": 1 if worn else 0,
            }
        )
    hist_df = pd.DataFrame(rows)
    preds = predict_vehicle_maintenance(
        [
            VehicleTelemetry(
                vehicle_id="v1",
                registration_number="HIST-1",
                odometer_km=200000.0,
                km_since_last_service=18000.0,
                vehicle_age_years=7.5,
                breakdown_count=3,
                avg_engine_temp_c=104.0,
                vibration_index=0.85,
            )
        ],
        historical_records=hist_df,
    )
    assert "historical_fleet_records" in preds[0].model_basis
    assert preds[0].failure_probability > 0.7
