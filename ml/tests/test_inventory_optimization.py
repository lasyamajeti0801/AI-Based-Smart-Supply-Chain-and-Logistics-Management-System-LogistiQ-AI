"""Tests for EOQ, safety stock, dynamic ROP, and stock risk models."""

import pytest

from ml.inventory_optimization.eoq import calculate_eoq, evaluate_eoq_with_discounts
from ml.inventory_optimization.reorder_point import (
    compute_dynamic_reorder_point,
    predict_dynamic_rop_from_series,
)
from ml.inventory_optimization.risk import assess_inventory_risk
from ml.inventory_optimization.safety_stock import (
    calculate_safety_stock,
    estimate_safety_stock_from_history,
)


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


def test_safety_stock_increases_with_service_level_and_variability() -> None:
    ss_95 = calculate_safety_stock(
        avg_daily_demand=25, demand_std=6, avg_lead_time_days=7, lead_time_std_days=1.5, service_level=0.95
    )
    ss_99 = calculate_safety_stock(
        avg_daily_demand=25, demand_std=6, avg_lead_time_days=7, lead_time_std_days=1.5, service_level=0.99
    )
    assert ss_99.safety_stock_units > ss_95.safety_stock_units
    assert ss_95.z_score == pytest.approx(1.6449, abs=0.01)

    hist_ss = estimate_safety_stock_from_history(
        daily_demands=[20, 24, 18, 30, 26, 22, 25],
        lead_times_days=[6, 7, 8, 7],
        service_level=0.95,
    )
    assert hist_ss.safety_stock_units > 0


def test_dynamic_reorder_point_seasonality_and_trigger() -> None:
    baseline = compute_dynamic_reorder_point(
        forecasted_daily_demand=20.0,
        demand_std=4.0,
        avg_lead_time_days=5.0,
        lead_time_std_days=1.0,
        service_level=0.95,
        seasonality_factor=1.0,
        current_net_stock=180,
    )
    peak = compute_dynamic_reorder_point(
        forecasted_daily_demand=20.0,
        demand_std=4.0,
        avg_lead_time_days=5.0,
        lead_time_std_days=1.0,
        service_level=0.95,
        seasonality_factor=1.4,
        current_net_stock=180,
    )
    assert peak.reorder_point_units > baseline.reorder_point_units
    assert baseline.should_reorder is False
    assert peak.should_reorder is True


def test_predict_dynamic_rop_captures_rising_trend() -> None:
    rising = predict_dynamic_rop_from_series(
        daily_demands=[10, 12, 14, 18, 22, 28, 32],
        lead_times_days=[5, 6, 5],
        service_level=0.95,
    )
    flat = predict_dynamic_rop_from_series(
        daily_demands=[15, 15, 15, 15, 15, 15, 15],
        lead_times_days=[5, 6, 5],
        service_level=0.95,
    )
    assert rising.trend_multiplier > 1.0
    assert rising.reorder_point_units > flat.reorder_point_units


def test_stockout_and_overstock_risk_classification() -> None:
    critical = assess_inventory_risk(
        sku="SKU-CRIT",
        current_net_stock=15,
        avg_daily_demand=12.0,
        demand_std=3.5,
        avg_lead_time_days=5.0,
        lead_time_std_days=1.0,
        unit_cost=25.0,
    )
    assert critical.stockout_risk_tier == "CRITICAL"
    assert critical.stockout_probability > 0.5
    assert critical.recommended_action == "REORDER_URGENT"
    assert critical.recommended_order_qty > 0

    overstock = assess_inventory_risk(
        sku="SKU-OVER",
        current_net_stock=5000,
        avg_daily_demand=8.0,
        demand_std=2.0,
        avg_lead_time_days=4.0,
        unit_cost=40.0,
    )
    assert overstock.stockout_risk_tier == "LOW"
    assert overstock.overstock_risk_tier == "HIGH"
    assert overstock.overstock_units > 0
    assert overstock.estimated_excess_annual_holding_cost > 0
    assert overstock.recommended_action == "LIQUIDATE_EXCESS"


