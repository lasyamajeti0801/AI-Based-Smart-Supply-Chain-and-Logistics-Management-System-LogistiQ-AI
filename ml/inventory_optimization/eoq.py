"""Economic Order Quantity (EOQ) optimization calculations."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class EOQResult:
    annual_demand: float
    ordering_cost: float
    holding_cost_per_unit: float
    eoq_units: int
    orders_per_year: float
    cycle_days: float
    annual_ordering_cost: float
    annual_holding_cost: float
    total_relevant_cost: float


def calculate_eoq(
    *,
    annual_demand: float,
    ordering_cost: float,
    holding_cost_per_unit: float,
) -> EOQResult:
    """Compute optimal Economic Order Quantity and associated cost metrics."""
    if annual_demand < 0 or ordering_cost < 0 or holding_cost_per_unit <= 0:
        raise ValueError(
            "annual_demand and ordering_cost must be >= 0, and holding_cost_per_unit must be > 0."
        )
    if annual_demand == 0 or ordering_cost == 0:
        return EOQResult(
            annual_demand=annual_demand,
            ordering_cost=ordering_cost,
            holding_cost_per_unit=holding_cost_per_unit,
            eoq_units=0,
            orders_per_year=0.0,
            cycle_days=0.0,
            annual_ordering_cost=0.0,
            annual_holding_cost=0.0,
            total_relevant_cost=0.0,
        )

    raw_eoq = math.sqrt((2.0 * annual_demand * ordering_cost) / holding_cost_per_unit)
    eoq_units = max(1, round(raw_eoq))
    orders_per_year = annual_demand / eoq_units
    cycle_days = 365.0 / orders_per_year
    annual_ordering_cost = orders_per_year * ordering_cost
    annual_holding_cost = (eoq_units / 2.0) * holding_cost_per_unit
    return EOQResult(
        annual_demand=round(annual_demand, 2),
        ordering_cost=round(ordering_cost, 2),
        holding_cost_per_unit=round(holding_cost_per_unit, 4),
        eoq_units=eoq_units,
        orders_per_year=round(orders_per_year, 2),
        cycle_days=round(cycle_days, 1),
        annual_ordering_cost=round(annual_ordering_cost, 2),
        annual_holding_cost=round(annual_holding_cost, 2),
        total_relevant_cost=round(annual_ordering_cost + annual_holding_cost, 2),
    )


def evaluate_eoq_with_discounts(
    *,
    annual_demand: float,
    ordering_cost: float,
    holding_rate: float,
    tiers: list[tuple[int, float]],
) -> dict[str, float | int]:
    """Select optimal order quantity across supplier quantity-discount tiers."""
    if not tiers or holding_rate <= 0:
        raise ValueError("At least one price tier and positive holding_rate are required.")

    best_qty = 0
    best_total_cost = float("inf")
    best_unit_price = 0.0

    sorted_tiers = sorted(tiers, key=lambda t: t[0])
    for idx, (min_qty, unit_price) in enumerate(sorted_tiers):
        upper_bound = sorted_tiers[idx + 1][0] - 1 if idx + 1 < len(sorted_tiers) else float("inf")
        holding_cost = unit_price * holding_rate
        raw_eoq = math.sqrt((2.0 * annual_demand * ordering_cost) / holding_cost)
        candidate_qty = max(min_qty, min(round(raw_eoq), int(upper_bound) if upper_bound != float("inf") else round(raw_eoq)))
        if candidate_qty < min_qty:
            candidate_qty = min_qty
        total_cost = (
            annual_demand * unit_price
            + (annual_demand / max(candidate_qty, 1)) * ordering_cost
            + (candidate_qty / 2.0) * holding_cost
        )
        if total_cost < best_total_cost:
            best_total_cost = total_cost
            best_qty = candidate_qty
            best_unit_price = unit_price

    return {
        "optimal_order_qty": best_qty,
        "unit_price": best_unit_price,
        "total_annual_cost": round(best_total_cost, 2),
    }
