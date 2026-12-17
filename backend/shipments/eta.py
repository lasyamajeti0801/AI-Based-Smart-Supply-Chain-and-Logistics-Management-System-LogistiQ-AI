"""Real-time shipment ETA and delivery delay risk estimation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.utils import timezone

from shipments.models import Shipment, ShipmentStatus


@dataclass
class EtaPredictionResult:
    tracking_number: str
    remaining_distance_km: float
    effective_speed_kmh: float
    estimated_remaining_minutes: int
    scheduled_eta: str
    predicted_eta: str
    delay_minutes: int
    delay_probability: float
    delay_risk_tier: str  # ON_TIME, AT_RISK, DELAYED


def predict_shipment_eta(
    shipment: Shipment,
    *,
    traffic_factor: float = 1.0,
    weather_factor: float = 1.0,
    now: datetime | None = None,
) -> EtaPredictionResult:
    """Estimate live shipment arrival timestamp and delay risk from remaining route telemetry."""
    ref_time = now or timezone.now()
    if shipment.status == ShipmentStatus.DELIVERED and shipment.delivered_at is not None:
        delay_min = round((shipment.delivered_at - shipment.scheduled_eta).total_seconds() / 60.0)
        return EtaPredictionResult(
            tracking_number=shipment.tracking_number,
            remaining_distance_km=0.0,
            effective_speed_kmh=shipment.average_speed_kmh,
            estimated_remaining_minutes=0,
            scheduled_eta=shipment.scheduled_eta.isoformat(),
            predicted_eta=shipment.delivered_at.isoformat(),
            delay_minutes=delay_min,
            delay_probability=1.0 if delay_min > 15 else 0.0,
            delay_risk_tier="DELAYED" if delay_min > 15 else "ON_TIME",
        )

    eff_speed = max(10.0, shipment.average_speed_kmh / max(1.0, traffic_factor * weather_factor))
    # If already dispatched, compute realized pace factor if distance shrunk
    if shipment.dispatched_at and shipment.total_distance_km > 0:
        traveled = max(0.0, shipment.total_distance_km - shipment.remaining_distance_km)
        elapsed_hours = max(0.05, (ref_time - shipment.dispatched_at).total_seconds() / 3600.0)
        if traveled >= 5.0:
            observed_speed = traveled / elapsed_hours
            eff_speed = max(10.0, min(110.0, 0.5 * eff_speed + 0.5 * observed_speed))

    rem_hours = shipment.remaining_distance_km / eff_speed
    rem_minutes = max(0, round(rem_hours * 60.0))
    pred_eta = ref_time + timedelta(minutes=rem_minutes)
    delay_min = round((pred_eta - shipment.scheduled_eta).total_seconds() / 60.0)

    if delay_min >= 30:
        tier = "DELAYED"
        prob = min(0.98, round(0.65 + (delay_min - 30) / 180.0, 2))
    elif delay_min > 0:
        tier = "AT_RISK"
        prob = round(0.35 + (delay_min / 30.0) * 0.3, 2)
    else:
        tier = "ON_TIME"
        prob = max(0.05, round(0.25 + (delay_min / 120.0), 2))

    return EtaPredictionResult(
        tracking_number=shipment.tracking_number,
        remaining_distance_km=round(shipment.remaining_distance_km, 2),
        effective_speed_kmh=round(eff_speed, 2),
        estimated_remaining_minutes=rem_minutes,
        scheduled_eta=shipment.scheduled_eta.isoformat(),
        predicted_eta=pred_eta.isoformat(),
        delay_minutes=delay_min,
        delay_probability=prob,
        delay_risk_tier=tier,
    )
