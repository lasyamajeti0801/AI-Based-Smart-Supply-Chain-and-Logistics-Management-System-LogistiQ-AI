"""Tests for statistical, XGBoost, and LSTM demand forecasting pipelines."""

import numpy as np
import pandas as pd

from ml.evaluation.metrics import compute_regression_metrics
from ml.forecasting.statistical import forecast_statistical
from ml.preprocessing.sales_pipeline import preprocess_sales_data


def _build_synthetic_sales(days: int = 60) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=days, freq="D")
    rows = []
    for i, d in enumerate(dates):
        seasonal = 8.0 * np.sin(2 * np.pi * (i % 7) / 7.0)
        qty = max(5.0, 40.0 + 0.15 * i + seasonal)
        rows.append(
            {
                "date": d.strftime("%Y-%m-%d"),
                "sku": "SKU-SYNTH-1",
                "quantity_sold": round(float(qty), 2),
                "promo_flag": 1 if i % 14 == 0 else 0,
                "unit_price": 24.5,
            }
        )
    cleaned, _ = preprocess_sales_data(pd.DataFrame(rows))
    return cleaned


def test_regression_metrics_handles_zero_actuals() -> None:
    metrics = compute_regression_metrics([0.0, 0.0], [1.0, 2.0])
    assert metrics["mae"] == 1.5
    assert metrics["mape"] is None


def test_statistical_forecast_baseline_produces_valid_horizon() -> None:
    df = _build_synthetic_sales(60)
    res_es = forecast_statistical(df, horizon=14, method="exponential_smoothing")
    res_ma = forecast_statistical(df, horizon=14, method="moving_average")

    assert len(res_es.forecast_dates) == 14
    assert len(res_es.forecast_values) == 14
    assert all(v >= 0.0 for v in res_es.forecast_values)
    assert res_es.metrics["mae"] is not None
    assert res_ma.metrics["rmse"] is not None
