"""Integration tests for multi-model demand forecasting API."""

import pandas as pd
import pytest
from accounts.models import User, UserRole
from organizations.models import Organization
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_forecasting_api_compares_statistical_xgboost_and_lstm() -> None:
    org = Organization.objects.create(name="Forecast API Org")
    analyst = User.objects.create_user(
        email="ml@forecast.test",
        password="Password123!",
        full_name="ML Analyst",
        role=UserRole.ANALYST,
        organization=org,
    )
    client = APIClient()
    client.force_authenticate(user=analyst)

    dates = pd.date_range("2026-01-01", periods=35, freq="D")
    records = [
        {
            "date": d.strftime("%Y-%m-%d"),
            "sku": "FC-100",
            "quantity_sold": 30 + (i % 7) * 2,
            "unit_price": 19.99,
        }
        for i, d in enumerate(dates)
    ]

    resp = client.post(
        "/api/analytics/forecasting/run/",
        {"sku": "FC-100", "horizon_days": 7, "records": records},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["best_model"] in {"statistical", "xgboost", "lstm"}
    assert len(resp.data["forecast_series"]) == 7
    assert "mae" in resp.data["metrics_summary"]["xgboost"]

    list_resp = client.get("/api/analytics/forecasting/")
    assert list_resp.status_code == 200
    assert list_resp.data["count"] == 1
