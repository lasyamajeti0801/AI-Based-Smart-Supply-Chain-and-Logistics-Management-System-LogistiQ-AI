"""Tests for EOQ, safety stock, dynamic ROP, and stock risk models."""

import pytest

from ml.inventory_optimization.eoq import calculate_eoq, evaluate_eoq_with_discounts


def test_calculate_eoq_exact_equilibrium() -> None:
    # D=1000, S=50, H=2.5 => sqrt(2*1000*50 / 2.5) = sqrt(40000) = 200
    res = calculate_eoq(annual_demand=1000, ordering_cost=50, holding_cost_per_unit=2.5)
    assert res.eoq_units == 200
    assert res.orders_per_year == 5.0
    assert res.annual_ordering_cost == 250.0
    assert res.annual_holding_cost == 250.0
    assert res.total_relevant_cost == 500.0


def test_eoq_with_quantity_discounts_and_validation() -> None:
    best = evaluate_eoq_with_discounts(
        annual_demand=2400,
        ordering_cost=40,
        holding_rate=0.20,
        tiers=[(1, 10.0), (500, 9.2), (1000, 8.8)],
    )
    assert best["optimal_order_qty"] >= 500
    assert best["unit_price"] <= 9.2

    with pytest.raises(ValueError):
        calculate_eoq(annual_demand=100, ordering_cost=20, holding_cost_per_unit=0)
