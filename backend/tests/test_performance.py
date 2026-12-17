"""Performance budget tests for critical REST APIs and AI inference pipelines."""

import time

import pandas as pd
import pytest
from accounts.models import User, UserRole
from organizations.models import Organization
from rest_framework.test import APIClient

from ml.forecasting.xgboost_model import forecast_xgboost
from ml.preprocessing.sales_pipeline import preprocess_sales_data
from ml.route_optimization.geo import Waypoint
from ml.route_optimization.ortools_vrp import compare_routing_algorithms


@pytest.mark.django_db
def test_api_latency_and_ml_inference_budgets() -> None:
    org = Organization.objects.create(name="PerfCorp")
    admin = User.objects.create_user(
        email="perf@perfcorp.io",
        password="Password123!",
        full_name="Perf Tester",
        role=UserRole.ORG_ADMIN,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    t0 = time.perf_counter()
    assert client.get("/api/health/").status_code == 200
    assert (time.perf_counter() - t0) < 0.5

    t1 = time.perf_counter()
    assert client.get("/api/analytics/overview/").status_code == 200
    assert (time.perf_counter() - t1) < 1.0

    # ML Demand Forecasting runtime budget (< 3s including preprocessing)
    dates = pd.date_range("2026-01-01", periods=40, freq="D")
    raw_df = pd.DataFrame(
        {
            "date": [d.strftime("%Y-%m-%d") for d in dates],
            "sku": "PERF-1",
            "quantity_sold": [25.0 + (i % 7) for i in range(len(dates))],
            "unit_price": 19.99,
        }
    )
    t2 = time.perf_counter()
    cleaned, _ = preprocess_sales_data(raw_df, sku="PERF-1")
    fc = forecast_xgboost(cleaned, horizon=14)
    assert len(fc.forecast_values) == 14
    assert (time.perf_counter() - t2) < 3.0

    # Route Optimization multi-algorithm budget (< 5s)
    wps = [
        Waypoint("DEPOT", "Hub", 30.2672, -97.7431, 0),
        Waypoint("S1", "A", 30.39, -97.72, 10),
        Waypoint("S2", "B", 30.28, -97.62, 15),
        Waypoint("S3", "C", 30.18, -97.79, 12),
    ]
    t3 = time.perf_counter()
    routes = compare_routing_algorithms(wps, num_vehicles=2, vehicle_capacity=30)
    assert len(routes["solutions"]) == 3
    assert (time.perf_counter() - t3) < 5.0
