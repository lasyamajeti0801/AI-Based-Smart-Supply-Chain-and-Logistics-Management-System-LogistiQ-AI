"""Time-series and regression evaluation metrics (MAE, RMSE, MAPE)."""

from __future__ import annotations

import numpy as np


def compute_regression_metrics(
    y_true: np.ndarray | list[float],
    y_pred: np.ndarray | list[float],
) -> dict[str, float | None]:
    """Compute MAE, RMSE, and MAPE (None when all actual values are zero)."""
    actual = np.asarray(y_true, dtype=float)
    pred = np.asarray(y_pred, dtype=float)
    if actual.shape != pred.shape or len(actual) == 0:
        raise ValueError("y_true and y_pred must be non-empty arrays of identical shape.")

    errors = actual - pred
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors**2)))

    nonzero_mask = np.abs(actual) > 1e-8
    mape: float | None = None
    if np.any(nonzero_mask):
        mape = float(np.mean(np.abs(errors[nonzero_mask] / actual[nonzero_mask])) * 100.0)

    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "mape": round(mape, 4) if mape is not None else None,
    }
