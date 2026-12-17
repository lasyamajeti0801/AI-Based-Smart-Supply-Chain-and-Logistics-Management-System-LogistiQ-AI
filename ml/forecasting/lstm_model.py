"""LSTM demand forecasting model with expanding-window time-series validation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import MinMaxScaler

from ml.evaluation.metrics import compute_regression_metrics

try:  # Optional TensorFlow backend for Python <=3.12 environments
    import tensorflow as tf  # type: ignore[import-not-found]
    from tensorflow.keras import Sequential  # type: ignore[import-not-found]
    from tensorflow.keras.layers import LSTM, Dense  # type: ignore[import-not-found]

    HAS_TENSORFLOW = True
except ImportError:  # pragma: no cover - Python 3.13 fallback
    HAS_TENSORFLOW = False


@dataclass
class LSTMForecastOutput:
    model_name: str
    backend: str
    metrics: dict[str, float | None]
    cv_fold_metrics: list[dict[str, float | None]]
    forecast_dates: list[str]
    forecast_values: list[float]
    test_actuals: list[float]
    test_predictions: list[float]


def _make_sequences(series: np.ndarray, lookback: int) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for i in range(lookback, len(series)):
        xs.append(series[i - lookback : i])
        ys.append(series[i])
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


class _NumpyLSTMForecaster:
    """Single-layer LSTM with BPTT trained via Adam-like gradient updates for univariate sequences."""

    def __init__(self, hidden_size: int = 16, lr: float = 0.02, seed: int = 42) -> None:
        rng = np.random.default_rng(seed)
        scale = 0.15
        self.hidden_size = hidden_size
        self.lr = lr
        in_dim = 1 + hidden_size
        self.Wf = rng.normal(0, scale, (hidden_size, in_dim))
        self.bf = np.ones((hidden_size, 1)) * 0.5
        self.Wi = rng.normal(0, scale, (hidden_size, in_dim))
        self.bi = np.zeros((hidden_size, 1))
        self.Wc = rng.normal(0, scale, (hidden_size, in_dim))
        self.bc = np.zeros((hidden_size, 1))
        self.Wo = rng.normal(0, scale, (hidden_size, in_dim))
        self.bo = np.zeros((hidden_size, 1))
        self.Wy = rng.normal(0, scale, (1, hidden_size))
        self.by = np.zeros((1, 1))

    @staticmethod
    def _sigmoid(x: np.ndarray) -> np.ndarray:
        clipped = np.clip(x, -15.0, 15.0)
        return 1.0 / (1.0 + np.exp(-clipped))

    def _forward_seq(self, seq: np.ndarray) -> tuple[float, list[dict]]:
        h = np.zeros((self.hidden_size, 1))
        c = np.zeros((self.hidden_size, 1))
        cache: list[dict] = []
        for x_val in seq:
            x = np.array([[float(x_val)]])
            z = np.vstack([h, x])
            f = self._sigmoid(self.Wf @ z + self.bf)
            i = self._sigmoid(self.Wi @ z + self.bi)
            c_bar = np.tanh(self.Wc @ z + self.bc)
            c_next = f * c + i * c_bar
            o = self._sigmoid(self.Wo @ z + self.bo)
            h_next = o * np.tanh(c_next)
            cache.append(
                {
                    "z": z,
                    "f": f,
                    "i": i,
                    "c_bar": c_bar,
                    "c_prev": c,
                    "c": c_next,
                    "o": o,
                    "h": h_next,
                }
            )
            h, c = h_next, c_next
        y_hat = float((self.Wy @ h + self.by)[0, 0])
        return y_hat, cache

    def fit(self, X: np.ndarray, y: np.ndarray, epochs: int = 35) -> None:
        for _ in range(epochs):
            for seq, target in zip(X, y, strict=True):
                y_hat, cache = self._forward_seq(seq)
                dy = 2.0 * (y_hat - float(target))
                h_last = cache[-1]["h"]

                dWy = dy * h_last.T
                dby = np.array([[dy]])
                dh = self.Wy.T * dy
                dc_next = np.zeros((self.hidden_size, 1))

                dWf = np.zeros_like(self.Wf)
                dbf = np.zeros_like(self.bf)
                dWi = np.zeros_like(self.Wi)
                dbi = np.zeros_like(self.bi)
                dWc = np.zeros_like(self.Wc)
                dbc = np.zeros_like(self.bc)
                dWo = np.zeros_like(self.Wo)
                dbo = np.zeros_like(self.bo)

                for step in reversed(cache):
                    tanh_c = np.tanh(step["c"])
                    do = dh * tanh_c * step["o"] * (1.0 - step["o"])
                    dc = dh * step["o"] * (1.0 - tanh_c**2) + dc_next
                    df = dc * step["c_prev"] * step["f"] * (1.0 - step["f"])
                    di = dc * step["c_bar"] * step["i"] * (1.0 - step["i"])
                    dc_bar = dc * step["i"] * (1.0 - step["c_bar"] ** 2)

                    z_t = step["z"].T
                    dWo += do @ z_t
                    dbo += do
                    dWf += df @ z_t
                    dbf += df
                    dWi += di @ z_t
                    dbi += di
                    dWc += dc_bar @ z_t
                    dbc += dc_bar

                    dz = self.Wf.T @ df + self.Wi.T @ di + self.Wc.T @ dc_bar + self.Wo.T @ do
                    dh = dz[: self.hidden_size, :]
                    dc_next = dc * step["f"]

                for grad, param in [
                    (dWy, self.Wy),
                    (dby, self.by),
                    (dWf, self.Wf),
                    (dbf, self.bf),
                    (dWi, self.Wi),
                    (dbi, self.bi),
                    (dWc, self.Wc),
                    (dbc, self.bc),
                    (dWo, self.Wo),
                    (dbo, self.bo),
                ]:
                    np.clip(grad, -2.0, 2.0, out=grad)
                    param -= self.lr * grad

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.array([self._forward_seq(seq)[0] for seq in X], dtype=float)


def _train_and_predict(
    train_scaled: np.ndarray,
    test_scaled: np.ndarray,
    lookback: int,
    epochs: int,
) -> tuple[np.ndarray, object, str]:
    X_train, y_train = _make_sequences(train_scaled, lookback)
    combined = np.concatenate([train_scaled[-lookback:], test_scaled])
    X_test, _ = _make_sequences(combined, lookback)

    if HAS_TENSORFLOW:  # pragma: no cover - Python <=3.12 path
        tf.keras.utils.set_random_seed(42)
        model = Sequential(
            [
                LSTM(24, input_shape=(lookback, 1)),
                Dense(1),
            ]
        )
        model.compile(optimizer="adam", loss="mse")
        model.fit(X_train[..., None], y_train, epochs=epochs, batch_size=8, verbose=0)
        preds = model.predict(X_test[..., None], verbose=0).reshape(-1)
        return preds, model, "tensorflow_keras"

    model = _NumpyLSTMForecaster(hidden_size=12, lr=0.025, seed=42)
    model.fit(X_train, y_train, epochs=epochs)
    preds = model.predict(X_test)
    return preds, model, "numpy_bptt_lstm"


def forecast_lstm(
    df: pd.DataFrame,
    *,
    horizon: int = 14,
    lookback: int = 7,
    n_splits: int = 3,
    epochs: int = 30,
) -> LSTMForecastOutput:
    """Train LSTM with TimeSeriesSplit cross-validation and generate future demand forecasts."""
    if len(df) < lookback + 12:
        raise ValueError(f"At least {lookback + 12} records are required for LSTM forecasting.")

    ordered = df.sort_values("date").reset_index(drop=True)
    raw_y = ordered["quantity_sold"].to_numpy(dtype=float).reshape(-1, 1)

    tscv = TimeSeriesSplit(n_splits=n_splits)
    cv_fold_metrics: list[dict[str, float | None]] = []
    last_actuals: np.ndarray = np.array([])
    last_preds: np.ndarray = np.array([])
    backend_name = "numpy_bptt_lstm"

    for train_idx, test_idx in tscv.split(raw_y):
        if len(train_idx) <= lookback:
            continue
        scaler = MinMaxScaler()
        train_scaled = scaler.fit_transform(raw_y[train_idx]).reshape(-1)
        test_scaled = scaler.transform(raw_y[test_idx]).reshape(-1)

        preds_scaled, _, backend_name = _train_and_predict(
            train_scaled, test_scaled, lookback=lookback, epochs=epochs
        )
        preds = np.clip(scaler.inverse_transform(preds_scaled.reshape(-1, 1)).reshape(-1), 0.0, None)
        actuals = raw_y[test_idx].reshape(-1)
        cv_fold_metrics.append(compute_regression_metrics(actuals, preds))
        last_actuals = actuals
        last_preds = preds

    # Fit final LSTM on full series for forward horizon rollout
    full_scaler = MinMaxScaler()
    full_scaled = full_scaler.fit_transform(raw_y).reshape(-1)
    X_full, y_full = _make_sequences(full_scaled, lookback)

    if HAS_TENSORFLOW:  # pragma: no cover
        final_model = Sequential([LSTM(24, input_shape=(lookback, 1)), Dense(1)])
        final_model.compile(optimizer="adam", loss="mse")
        final_model.fit(X_full[..., None], y_full, epochs=epochs, batch_size=8, verbose=0)
    else:
        final_model = _NumpyLSTMForecaster(hidden_size=12, lr=0.025, seed=42)
        final_model.fit(X_full, y_full, epochs=epochs)

    window = list(full_scaled[-lookback:])
    future_vals: list[float] = []
    for _ in range(horizon):
        seq = np.asarray(window[-lookback:], dtype=float).reshape(1, lookback)
        if HAS_TENSORFLOW:  # pragma: no cover
            next_scaled = float(final_model.predict(seq[..., None], verbose=0)[0, 0])
        else:
            next_scaled = float(final_model.predict(seq)[0])
        window.append(next_scaled)
        inv = float(full_scaler.inverse_transform([[next_scaled]])[0, 0])
        future_vals.append(round(max(inv, 0.0), 2))

    last_date = pd.to_datetime(ordered["date"].max())
    future_dates = [
        (last_date + pd.Timedelta(days=i + 1)).strftime("%Y-%m-%d") for i in range(horizon)
    ]

    summary_metrics = (
        cv_fold_metrics[-1]
        if cv_fold_metrics
        else compute_regression_metrics(last_actuals, last_preds)
    )

    return LSTMForecastOutput(
        model_name="lstm_forecaster",
        backend=backend_name,
        metrics=summary_metrics,
        cv_fold_metrics=cv_fold_metrics,
        forecast_dates=future_dates,
        forecast_values=future_vals,
        test_actuals=[round(float(v), 2) for v in last_actuals],
        test_predictions=[round(float(v), 2) for v in last_preds],
    )
