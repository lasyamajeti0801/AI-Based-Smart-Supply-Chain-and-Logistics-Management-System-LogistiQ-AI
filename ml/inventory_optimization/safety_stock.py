"""Safety stock estimation considering demand and supplier lead-time variability."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np


@dataclass
class SafetyStockResult:
    service_level: float
    z_score: float
    avg_daily_demand: float
    demand_std: float
    avg_lead_time_days: float
    lead_time_std_days: float
    safety_stock_units: int


def calculate_safety_stock(
    *,
    avg_daily_demand: float,
    demand_std: float,
    avg_lead_time_days: float,
    lead_time_std_days: float = 0.0,
    service_level: float = 0.95,
) -> SafetyStockResult:
    """Estimate safety stock using combined demand and lead-time variance."""
    if not 0.5 <= service_level < 1.0:
        raise ValueError("service_level must be in [0.5, 1.0).")
    if avg_daily_demand < 0 or demand_std < 0 or avg_lead_time_days < 0 or lead_time_std_days < 0:
        raise ValueError("Demand and lead-time statistics must be non-negative.")

    z = NormalDist().inv_cdf(service_level)
    combined_std = math.sqrt(
        avg_lead_time_days * (demand_std**2) + (avg_daily_demand**2) * (lead_time_std_days**2)
    )
    ss_units = math.ceil(z * combined_std) if combined_std > 0 else 0
    return SafetyStockResult(
        service_level=service_level,
        z_score=round(z, 4),
        avg_daily_demand=round(avg_daily_demand, 2),
        demand_std=round(demand_std, 2),
        avg_lead_time_days=round(avg_lead_time_days, 2),
        lead_time_std_days=round(lead_time_std_days, 2),
        safety_stock_units=ss_units,
    )


def estimate_safety_stock_from_history(
    *,
    daily_demands: list[float] | np.ndarray,
    lead_times_days: list[float] | np.ndarray,
    service_level: float = 0.95,
) -> SafetyStockResult:
    """Compute safety stock directly from historical demand and delivery lead-time samples."""
    demands = np.asarray(daily_demands, dtype=float)
    leads = np.asarray(lead_times_days, dtype=float)
    if len(demands) == 0 or len(leads) == 0:
        raise ValueError("Historical demand and lead-time arrays must be non-empty.")

    return calculate_safety_stock(
        avg_daily_demand=float(np.mean(demands)),
        demand_std=float(np.std(demands, ddof=1)) if len(demands) > 1 else 0.0,
        avg_lead_time_days=float(np.mean(leads)),
        lead_time_std_days=float(np.std(leads, ddof=1)) if len(leads) > 1 else 0.0,
        service_level=service_level,
    )
