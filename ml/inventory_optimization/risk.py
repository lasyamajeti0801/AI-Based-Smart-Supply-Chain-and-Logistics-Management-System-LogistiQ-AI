"""Stockout and overstock risk prediction plus combined inventory replenishment recommendations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

from ml.inventory_optimization.eoq import calculate_eoq
from ml.inventory_optimization.reorder_point import compute_dynamic_reorder_point


@dataclass
class InventoryRiskAssessment:
    sku: str
    current_net_stock: int
    avg_daily_demand: float
    days_of_supply: float
    reorder_point_units: int
    safety_stock_units: int
    eoq_units: int
    stockout_probability: float
    stockout_risk_tier: str  # CRITICAL, HIGH, MEDIUM, LOW
    overstock_units: int
    overstock_risk_tier: str  # HIGH, MEDIUM, NONE
    estimated_excess_annual_holding_cost: float
    recommended_action: str  # REORDER_URGENT, REORDER_STANDARD, HOLD, LIQUIDATE_EXCESS
    recommended_order_qty: int
    rationale: str


def assess_inventory_risk(
    *,
    sku: str,
    current_net_stock: int,
    avg_daily_demand: float,
    demand_std: float,
    avg_lead_time_days: float,
    lead_time_std_days: float = 0.0,
    unit_cost: float = 10.0,
    ordering_cost: float = 50.0,
    holding_rate: float = 0.2,
    service_level: float = 0.95,
    seasonality_factor: float = 1.0,
    trend_multiplier: float = 1.0,
) -> InventoryRiskAssessment:
    """Evaluate stockout & overstock risks and compute data-driven replenishment qty."""
    if current_net_stock < 0:
        current_net_stock = 0
    if unit_cost <= 0 or holding_rate <= 0:
        raise ValueError("unit_cost and holding_rate must be positive.")

    rop = compute_dynamic_reorder_point(
        forecasted_daily_demand=avg_daily_demand,
        demand_std=demand_std,
        avg_lead_time_days=avg_lead_time_days,
        lead_time_std_days=lead_time_std_days,
        service_level=service_level,
        seasonality_factor=seasonality_factor,
        trend_multiplier=trend_multiplier,
        current_net_stock=current_net_stock,
    )

    adjusted_daily = rop.adjusted_daily_demand
    annual_demand = adjusted_daily * 365.0
    holding_cost_per_unit = max(0.01, unit_cost * holding_rate)
    eoq = calculate_eoq(
        annual_demand=annual_demand,
        ordering_cost=ordering_cost,
        holding_cost_per_unit=holding_cost_per_unit,
    )

    days_of_supply = (
        round(current_net_stock / adjusted_daily, 1) if adjusted_daily > 0 else (999.0 if current_net_stock > 0 else 0.0)
    )

    # Stockout probability during replenishment lead time
    adjusted_std = demand_std * seasonality_factor * trend_multiplier
    combined_std = math.sqrt(
        avg_lead_time_days * (adjusted_std**2) + (adjusted_daily**2) * (lead_time_std_days**2)
    )
    if combined_std > 0:
        z_obs = (current_net_stock - rop.lead_time_demand) / combined_std
        stockout_prob = float(1.0 - NormalDist().cdf(z_obs))
    else:
        stockout_prob = 1.0 if current_net_stock < rop.lead_time_demand else 0.0
    stockout_prob = round(min(1.0, max(0.0, stockout_prob)), 4)

    if current_net_stock <= rop.safety_stock_units or stockout_prob >= 0.45:
        stockout_tier = "CRITICAL"
    elif current_net_stock <= rop.reorder_point_units or stockout_prob >= 0.20:
        stockout_tier = "HIGH"
    elif stockout_prob >= 0.08:
        stockout_tier = "MEDIUM"
    else:
        stockout_tier = "LOW"

    # Overstock: inventory materially above optimal cycle ceiling (ROP + EOQ)
    healthy_ceiling = rop.reorder_point_units + max(eoq.eoq_units, math.ceil(adjusted_daily * 14))
    overstock_units = max(0, current_net_stock - healthy_ceiling)
    if overstock_units > max(eoq.eoq_units, 10) and days_of_supply > 90:
        overstock_tier = "HIGH"
    elif overstock_units > 0 and days_of_supply > 45:
        overstock_tier = "MEDIUM"
    else:
        overstock_tier = "NONE"

    excess_holding_cost = round(overstock_units * holding_cost_per_unit, 2)

    if stockout_tier == "CRITICAL":
        action = "REORDER_URGENT"
        qty = max(eoq.eoq_units, rop.reorder_point_units + rop.safety_stock_units - current_net_stock)
        rationale = (
            f"Net stock ({current_net_stock}) covers only {days_of_supply} days; "
            f"stockout probability {stockout_prob:.0%} within {avg_lead_time_days:.1f}d lead time."
        )
    elif stockout_tier == "HIGH":
        action = "REORDER_STANDARD"
        qty = max(eoq.eoq_units, rop.reorder_point_units - current_net_stock + rop.safety_stock_units)
        rationale = (
            f"Stock ({current_net_stock}) is at or below dynamic ROP ({rop.reorder_point_units}); "
            f"replenish EOQ-aligned batch ({qty} units)."
        )
    elif overstock_tier in {"HIGH", "MEDIUM"}:
        action = "LIQUIDATE_EXCESS"
        qty = 0
        rationale = (
            f"Excess {overstock_units} units above optimal ceiling ({healthy_ceiling}); "
            f"{days_of_supply} days of supply incurs ~${excess_holding_cost:.2f}/yr excess holding cost."
        )
    else:
        action = "HOLD"
        qty = 0
        rationale = (
            f"Inventory ({current_net_stock} units, {days_of_supply} days supply) is within "
            f"healthy bounds [{rop.reorder_point_units}, {healthy_ceiling}]."
        )

    return InventoryRiskAssessment(
        sku=sku,
        current_net_stock=current_net_stock,
        avg_daily_demand=adjusted_daily,
        days_of_supply=days_of_supply,
        reorder_point_units=rop.reorder_point_units,
        safety_stock_units=rop.safety_stock_units,
        eoq_units=eoq.eoq_units,
        stockout_probability=stockout_prob,
        stockout_risk_tier=stockout_tier,
        overstock_units=overstock_units,
        overstock_risk_tier=overstock_tier,
        estimated_excess_annual_holding_cost=excess_holding_cost,
        recommended_action=action,
        recommended_order_qty=qty,
        rationale=rationale,
    )
