"""Tests for historical sales preprocessing and chronological split."""

import pandas as pd
import pytest

from ml.preprocessing.sales_pipeline import (
    chronological_split,
    preprocess_sales_data,
    validate_sales_schema,
)


def test_sales_preprocessing_cleans_duplicates_and_prevents_leakage() -> None:
    dates = pd.date_range("2026-01-01", periods=30, freq="D")
    rows = [
        {
            "date": d.strftime("%Y-%m-%d"),
            "sku": "SKU-A",
            "quantity_sold": 20 + (i % 7),
            "promo_flag": 1 if i % 10 == 0 else 0,
            "unit_price": 15.0,
        }
        for i, d in enumerate(dates)
    ]
    # Add a duplicate date and a missing quantity row
    rows.append({"date": "2026-01-05", "sku": "SKU-A", "quantity_sold": 24, "promo_flag": 0, "unit_price": 15.0})
    rows[10]["quantity_sold"] = None

    df = pd.DataFrame(rows)
    cleaned, report = preprocess_sales_data(df, sku="sku-a")

    assert report.duplicates_removed == 1
    assert report.missing_values_imputed >= 1
    assert report.cleaned_rows == 30
    assert {"lag_1", "lag_7", "rolling_mean_7", "day_of_week"}.issubset(cleaned.columns)

    train_df, test_df = chronological_split(cleaned, test_ratio=0.2)
    assert len(train_df) == 24
    assert len(test_df) == 6
    assert train_df["date"].max() < test_df["date"].min()


def test_validate_sales_schema_rejects_missing_columns() -> None:
    with pytest.raises(ValueError, match="Missing required sales columns"):
        validate_sales_schema(pd.DataFrame([{"date": "2026-01-01"}]))
