"""XGBoost demand forecasting pipeline with chronological evaluation and iterative horizon rollout."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from ml.evaluation.metrics import compute_regression_metrics
from ml.preprocessing.sales_pipeline import chronological_split

FEATURE_COLUMNS = [
    "day_of_week",
    "day_of_month",
    "month",
    "is_weekend",
    "promo_flag",
    "unit_price",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
    "rolling_std_7",
]


@dataclass
class XGBoostForecastOutput:
    model_name: str
    metrics: dict[str, float | None]
    forecast_dates: list[str]
    forecast_values: list[float]
    test_actuals: list[float]
    test_predictions: list[float]
    feature_importances: dict[str, float]


def forecast_xgboost(
    df: pd.DataFrame,
    *,
    horizon: int = 14,
    test_ratio: float = 0.2,
    n_estimators: int = 120,
    max_depth: int = 4,
    learning_rate: float = 0.08,
) -> XGBoostForecastOutput:
    """Train XGBRegressor on chronological split, evaluate holdout, and forecast future demand."""
    if len(df) < 15:
        raise ValueError("At least 15 historical records are required for XGBoost forecasting.")

    ordered = df.sort_values("date").reset_index(drop=True)
    train_df, test_df = chronological_split(ordered, test_ratio=test_ratio)

    model = XGBRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        learning_rate=learning_rate,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        n_jobs=1,
    )
    model.fit(train_df[FEATURE_COLUMNS], train_df["quantity_sold"])

    test_preds = np.clip(model.predict(test_df[FEATURE_COLUMNS]), 0.0, None)
    test_y = test_df["quantity_sold"].to_numpy(dtype=float)
    metrics = compute_regression_metrics(test_y, test_preds)

    # Retrain on full available history for forward horizon prediction
    full_model = XGBRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        learning_rate=learning_rate,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        n_jobs=1,
    )
    full_model.fit(ordered[FEATURE_COLUMNS], ordered["quantity_sold"])

    history = list(ordered["quantity_sold"].astype(float))
    last_price = float(ordered["unit_price"].iloc[-1])
    last_date = pd.to_datetime(ordered["date"].max())

    future_dates: list[str] = []
    future_vals: list[float] = []
    for step in range(1, horizon + 1):
        next_dt = last_date + pd.Timedelta(days=step)
        lag_1 = history[-1]
        lag_7 = history[-7] if len(history) >= 7 else lag_1
        window = history[-7:]
        row = pd.DataFrame(
            [
                {
                    "day_of_week": next_dt.dayofweek,
                    "day_of_month": next_dt.day,
                    "month": next_dt.month,
                    "is_weekend": int(next_dt.dayofweek >= 5),
                    "promo_flag": 0,
                    "unit_price": last_price,
                    "lag_1": lag_1,
                    "lag_7": lag_7,
                    "rolling_mean_7": float(np.mean(window)),
                    "rolling_std_7": float(np.std(window, ddof=1)) if len(window) > 1 else 0.0,
                }
            ]
        )
        pred = max(float(full_model.predict(row[FEATURE_COLUMNS])[0]), 0.0)
        future_dates.append(next_dt.strftime("%Y-%m-%d"))
        future_vals.append(round(pred, 2))
        history.append(pred)

    importances = {
        col: round(float(val), 4)
        for col, val in zip(FEATURE_COLUMNS, full_model.feature_importances_, strict=True)
    }

    return XGBoostForecastOutput(
        model_name="xgboost_regressor",
        metrics=metrics,
        forecast_dates=future_dates,
        forecast_values=future_vals,
        test_actuals=[round(float(v), 2) for v in test_y],
        test_predictions=[round(float(v), 2) for v in test_preds],
        feature_importances=importances,
    )
