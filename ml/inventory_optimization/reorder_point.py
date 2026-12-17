"""Dynamic reorder point (ROP) prediction combining forecasted demand, seasonality, and safety stock."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ml.inventory_optimization.safety_stock import (
    calculate_safety_stock,
)


@dataclass
class DynamicROPResult:
    base_daily_demand: float
    adjusted_daily_demand: float
    trend_multiplier: float
    seasonality_factor: float
    avg_lead_time_days: float
    lead_time_demand: float
    safety_stock_units: int
    reorder_point_units: int
    service_level: float
    should_reorder: bool | None = None
    recommended_trigger_buffer: int = 0


def compute_dynamic_reorder_point(
    *,
    forecasted_daily_demand: float,
    demand_std: float,
    avg_lead_time_days: float,
    lead_time_std_days: float = 0.0,
    service_level: float = 0.95,
    seasonality_factor: float = 1.0,
    trend_multiplier: float = 1.0,
    current_net_stock: int | None = None,
) -> DynamicROPResult:
    """Calculate dynamic ROP with seasonality, trend multipliers, and stochastic safety stock."""
    if forecasted_daily_demand < 0 or demand_std < 0 or avg_lead_time_days < 0 or lead_time_std_days < 0:
        raise ValueError("Demand and lead-time values must be non-negative.")
    if seasonality_factor <= 0 or trend_multiplier <= 0:
        raise ValueError("seasonality_factor and trend_multiplier must be positive.")

    adjusted_daily_demand = forecasted_daily_demand * seasonality_factor * trend_multiplier
    adjusted_std = demand_std * seasonality_factor * trend_multiplier

    ss = calculate_safety_stock(
        avg_daily_demand=adjusted_daily_demand,
        demand_std=adjusted_std,
        avg_lead_time_days=avg_lead_time_days,
        lead_time_std_days=lead_time_std_days,
        service_level=service_level,
    )
    lead_time_demand = adjusted_daily_demand * avg_lead_time_days
    rop_units = math.ceil(lead_time_demand + ss.safety_stock_units)

    should_reorder: bool | None = None
    buffer = 0
    if current_net_stock is not None:
        should_reorder = current_net_stock <= rop_units
        buffer = current_net_stock - rop_units

    return DynamicROPResult(
        base_daily_demand=round(forecasted_daily_demand, 2),
        adjusted_daily_demand=round(adjusted_daily_demand, 2),
        trend_multiplier=round(trend_multiplier, 4),
        seasonality_factor=round(seasonality_factor, 4),
        avg_lead_time_days=round(avg_lead_time_days, 2),
        lead_time_demand=round(lead_time_demand, 2),
        safety_stock_units=ss.safety_stock_units,
        reorder_point_units=rop_units,
        service_level=service_level,
        should_reorder=should_reorder,
        recommended_trigger_buffer=buffer,
    )


def predict_dynamic_rop_from_series(
    *,
    daily_demands: list[float] | np.ndarray,
    lead_times_days: list[float] | np.ndarray,
    service_level: float = 0.95,
    seasonality_factor: float = 1.0,
    ewma_alpha: float = 0.3,
    current_net_stock: int | None = None,
) -> DynamicROPResult:
    """Estimate next-cycle daily demand via EWMA + short-term trend and return dynamic ROP."""
    demands = np.asarray(daily_demands, dtype=float)
    leads = np.asarray(lead_times_days, dtype=float)
    if len(demands) == 0 or len(leads) == 0:
        raise ValueError("daily_demands and lead_times_days must not be empty.")
    if not 0 < ewma_alpha <= 1.0:
        raise ValueError("ewma_alpha must be in (0, 1].")

    # Compute exponentially weighted demand to capture recent velocity
    level = float(demands[0])
    for value in demands[1:]:
        level = ewma_alpha * float(value) + (1.0 - ewma_alpha) * level

    mean_demand = float(np.mean(demands))
    if len(demands) >= 6 and mean_demand > 0:
        recent_mean = float(np.mean(demands[-3:]))
        older_mean = float(np.mean(demands[:-3]))
        raw_ratio = recent_mean / max(older_mean, 1e-6)
        trend_multiplier = float(np.clip(raw_ratio, 0.75, 1.5))
    else:
        trend_multiplier = 1.0

    demand_std = float(np.std(demands, ddof=1)) if len(demands) > 1 else 0.0
    avg_lt = float(np.mean(leads))
    lt_std = float(np.std(leads, ddof=1)) if len(leads) > 1 else 0.0

    return compute_dynamic_reorder_point(
        forecasted_daily_demand=max(0.0, level),
        demand_std=demand_std,
        avg_lead_time_days=avg_lt,
        lead_time_std_days=lt_std,
        service_level=service_level,
        seasonality_factor=seasonality_factor,
        trend_multiplier=trend_multiplier,
        current_net_stock=current_net_stock,
    )
