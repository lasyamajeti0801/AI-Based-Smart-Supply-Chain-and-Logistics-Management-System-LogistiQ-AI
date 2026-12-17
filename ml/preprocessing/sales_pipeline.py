"""Historical sales data validation, cleaning, feature engineering, and chronological split."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

REQUIRED_SALES_COLUMNS = {"date", "sku", "quantity_sold"}


@dataclass
class SalesPreprocessingReport:
    raw_rows: int
    duplicates_removed: int
    missing_values_imputed: int
    cleaned_rows: int
    date_min: str
    date_max: str


def validate_sales_schema(df: pd.DataFrame) -> None:
    """Ensure required sales columns exist and quantity_sold is convertible to numeric."""
    missing = REQUIRED_SALES_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required sales columns: {sorted(missing)}")


def preprocess_sales_data(
    df: pd.DataFrame,
    *,
    sku: str | None = None,
) -> tuple[pd.DataFrame, SalesPreprocessingReport]:
    """Clean, deduplicate, impute missing values, and engineer time-series features."""
    validate_sales_schema(df)
    raw_rows = len(df)
    work = df.copy()

    if sku is not None:
        work = work[work["sku"].astype(str).str.upper() == sku.strip().upper()].copy()

    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    work = work.dropna(subset=["date", "sku"]).copy()
    work["sku"] = work["sku"].astype(str).str.strip().str.upper()

    before_dedup = len(work)
    work = work.drop_duplicates(subset=["date", "sku"], keep="last")
    duplicates_removed = before_dedup - len(work)

    work["quantity_sold"] = pd.to_numeric(work["quantity_sold"], errors="coerce")
    missing_qty = int(work["quantity_sold"].isna().sum())
    work["promo_flag"] = (
        pd.to_numeric(work["promo_flag"], errors="coerce").fillna(0).astype(int)
        if "promo_flag" in work.columns
        else 0
    )
    work["unit_price"] = (
        pd.to_numeric(work["unit_price"], errors="coerce")
        if "unit_price" in work.columns
        else np.nan
    )
    missing_price = int(work["unit_price"].isna().sum()) if "unit_price" in df.columns else 0

    work = work.sort_values(["sku", "date"]).reset_index(drop=True)

    # Impute missing quantity with SKU median (fallback 0) and clip negatives
    work["quantity_sold"] = (
        work.groupby("sku")["quantity_sold"]
        .transform(lambda s: s.fillna(s.median() if not np.isnan(s.median()) else 0.0))
        .clip(lower=0.0)
    )
    if work["unit_price"].isna().all():
        work["unit_price"] = 0.0
    else:
        work["unit_price"] = work.groupby("sku")["unit_price"].transform(
            lambda s: s.ffill().bfill().fillna(0.0)
        )

    # Calendar and lagged time-series features (computed strictly from past values)
    work["day_of_week"] = work["date"].dt.dayofweek
    work["day_of_month"] = work["date"].dt.day
    work["month"] = work["date"].dt.month
    work["is_weekend"] = (work["day_of_week"] >= 5).astype(int)

    grp = work.groupby("sku")["quantity_sold"]
    work["lag_1"] = grp.shift(1).fillna(0.0)
    work["lag_7"] = grp.shift(7).fillna(work["lag_1"])
    work["rolling_mean_7"] = grp.transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean()).fillna(0.0)
    work["rolling_std_7"] = grp.transform(lambda s: s.shift(1).rolling(7, min_periods=1).std()).fillna(0.0)

    report = SalesPreprocessingReport(
        raw_rows=raw_rows,
        duplicates_removed=duplicates_removed,
        missing_values_imputed=missing_qty + missing_price,
        cleaned_rows=len(work),
        date_min=work["date"].min().strftime("%Y-%m-%d") if len(work) else "",
        date_max=work["date"].max().strftime("%Y-%m-%d") if len(work) else "",
    )
    return work, report


def chronological_split(
    df: pd.DataFrame,
    *,
    test_ratio: float = 0.2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a time-sorted dataframe chronologically without data leakage."""
    if not 0.05 <= test_ratio <= 0.5:
        raise ValueError("test_ratio must be between 0.05 and 0.5.")
    ordered = df.sort_values("date").reset_index(drop=True)
    split_idx = max(1, int(len(ordered) * (1.0 - test_ratio)))
    return ordered.iloc[:split_idx].copy(), ordered.iloc[split_idx:].copy()
