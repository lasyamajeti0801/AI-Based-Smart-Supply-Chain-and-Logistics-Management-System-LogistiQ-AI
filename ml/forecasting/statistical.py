"""Statistical demand forecasting baselines (Moving Average & Exponential Smoothing)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ml.evaluation.metrics import compute_regression_metrics
from ml.preprocessing.sales_pipeline import chronological_split


@dataclass
class ForecastResult:
    model_name: str
    metrics: dict[str, float | None]
    forecast_dates: list[str]
    forecast_values: list[float]
    test_actuals: list[float]
    test_predictions: list[float]


def _moving_average_predict(history: np.ndarray, horizon: int, window: int = 7) -> np.ndarray:
    buf = list(history.astype(float))
    preds: list[float] = []
    for _ in range(horizon):
        val = float(np.mean(buf[-min(window, len(buf)) :])) if buf else 0.0
        val = max(val, 0.0)
        preds.append(val)
        buf.append(val)
    return np.asarray(preds, dtype=float)


def _holt_seasonal_predict(
    history: np.ndarray,
    horizon: int,
    *,
    alpha: float = 0.35,
    beta: float = 0.1,
    season_length: int = 7,
) -> np.ndarray:
    """Double exponential smoothing with additive weekly seasonal indices."""
    y = history.astype(float)
    n = len(y)
    if n == 0:
        return np.zeros(horizon, dtype=float)

    level = float(y[0])
    trend = float(y[1] - y[0]) if n > 1 else 0.0
    seasonal = np.zeros(season_length, dtype=float)
    if n >= season_length:
        base_mean = float(np.mean(y[:season_length]))
        for s in range(season_length):
            seasonal[s] = y[s] - base_mean

    for t in range(n):
        s_idx = t % season_length
        prev_level = level
        deseasonalized = y[t] - seasonal[s_idx]
        level = alpha * deseasonalized + (1 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1 - beta) * trend
        seasonal[s_idx] = 0.2 * (y[t] - level) + 0.8 * seasonal[s_idx]

    preds = np.array(
        [
            max(level + (h + 1) * trend + seasonal[(n + h) % season_length], 0.0)
            for h in range(horizon)
        ],
        dtype=float,
    )
    return preds


def forecast_statistical(
    df: pd.DataFrame,
    *,
    horizon: int = 14,
    method: str = "exponential_smoothing",
    test_ratio: float = 0.2,
) -> ForecastResult:
    """Evaluate statistical forecasting chronologically and generate future horizon predictions."""
    if len(df) < 10:
        raise ValueError("At least 10 historical records are required for statistical forecasting.")

    train_df, test_df = chronological_split(df, test_ratio=test_ratio)
    train_y = train_df["quantity_sold"].to_numpy(dtype=float)
    test_y = test_df["quantity_sold"].to_numpy(dtype=float)

    predictor = (
        _moving_average_predict if method == "moving_average" else _holt_seasonal_predict
    )
    test_preds = predictor(train_y, len(test_y))
    metrics = compute_regression_metrics(test_y, test_preds)

    full_y = df.sort_values("date")["quantity_sold"].to_numpy(dtype=float)
    future_preds = predictor(full_y, horizon)
    last_date = pd.to_datetime(df["date"].max())
    future_dates = [
        (last_date + pd.Timedelta(days=i + 1)).strftime("%Y-%m-%d") for i in range(horizon)
    ]

    return ForecastResult(
        model_name=f"statistical_{method}",
        metrics=metrics,
        forecast_dates=future_dates,
        forecast_values=[round(float(v), 2) for v in future_preds],
        test_actuals=[round(float(v), 2) for v in test_y],
        test_predictions=[round(float(v), 2) for v in test_preds],
    )
