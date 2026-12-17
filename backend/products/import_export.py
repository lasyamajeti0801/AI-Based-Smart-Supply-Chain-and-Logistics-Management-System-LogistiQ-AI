"""CSV and Excel product catalog import and export with row validation."""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from openpyxl import Workbook, load_workbook
from organizations.models import Organization

from products.models import Category, Product

EXPORT_COLUMNS = [
    "sku",
    "name",
    "barcode",
    "category_code",
    "unit_of_measure",
    "unit_cost",
    "selling_price",
    "reorder_level",
]


def export_products_csv(queryset: QuerySet[Product]) -> bytes:
    """Serialize product queryset into UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(EXPORT_COLUMNS)
    for p in queryset.select_related("category"):
        writer.writerow(
            [
                p.sku,
                p.name,
                p.barcode,
                p.category.code if p.category else "",
                p.unit_of_measure,
                f"{p.unit_cost:.2f}",
                f"{p.selling_price:.2f}",
                p.reorder_level,
            ]
        )
    return buf.getvalue().encode("utf-8")


def export_products_xlsx(queryset: QuerySet[Product]) -> bytes:
    """Serialize product queryset into an Excel (.xlsx) workbook."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Products"
    ws.append(EXPORT_COLUMNS)
    for p in queryset.select_related("category"):
        ws.append(
            [
                p.sku,
                p.name,
                p.barcode,
                p.category.code if p.category else "",
                p.unit_of_measure,
                float(p.unit_cost),
                float(p.selling_price),
                p.reorder_level,
            ]
        )
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _parse_rows(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    ext = Path(filename).suffix.lower()
    if ext == ".csv":
        text = raw_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items()} for row in reader]
    if ext == ".xlsx":
        wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        headers = [str(h or "").strip().lower() for h in next(rows_iter, ())]
        parsed: list[dict[str, Any]] = []
        for values in rows_iter:
            if not any(v is not None and str(v).strip() for v in values):
                continue
            parsed.append(
                {
                    headers[i]: str(values[i]).strip() if i < len(values) and values[i] is not None else ""
                    for i in range(len(headers))
                }
            )
        return parsed
    raise ValueError("Unsupported file format. Upload a .csv or .xlsx file.")


def import_products_from_file(
    filename: str,
    raw_bytes: bytes,
    organization: Organization,
) -> dict[str, Any]:
    """Validate and import products from CSV or Excel into the target organization."""
    rows = _parse_rows(filename, raw_bytes)
    if not rows:
        return {"created": 0, "updated": 0, "errors": [{"row": 0, "error": "File contains no data rows."}]}

    required = {"sku", "name"}
    missing_cols = required - set(rows[0].keys())
    if missing_cols:
        return {
            "created": 0,
            "updated": 0,
            "errors": [{"row": 1, "error": f"Missing required columns: {sorted(missing_cols)}"}],
        }

    errors: list[dict[str, Any]] = []
    seen_skus: set[str] = set()
    validated_items: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, start=2):
        sku = row.get("sku", "").upper()
        name = row.get("name", "")
        if not sku or not name:
            errors.append({"row": idx, "error": "Both sku and name are required."})
            continue
        if sku in seen_skus:
            errors.append({"row": idx, "error": f"Duplicate SKU '{sku}' in import file."})
            continue
        seen_skus.add(sku)

        try:
            unit_cost = Decimal(row.get("unit_cost") or "0")
            selling_price = Decimal(row.get("selling_price") or "0")
            reorder_level = int(float(row.get("reorder_level") or 20))
            if unit_cost < 0 or selling_price < 0 or reorder_level < 0:
                raise ValueError("Negative values not permitted.")
        except (InvalidOperation, ValueError) as exc:
            errors.append({"row": idx, "error": f"Invalid numeric field: {exc}"})
            continue

        validated_items.append(
            {
                "sku": sku,
                "name": name,
                "barcode": row.get("barcode", ""),
                "category_code": row.get("category_code", "").upper(),
                "unit_of_measure": row.get("unit_of_measure") or "UNIT",
                "unit_cost": unit_cost,
                "selling_price": selling_price,
                "reorder_level": reorder_level,
            }
        )

    if errors:
        return {"created": 0, "updated": 0, "errors": errors}

    created = 0
    updated = 0
    with transaction.atomic():
        categories = {
            c.code.upper(): c for c in Category.objects.filter(organization=organization)
        }
        for item in validated_items:
            cat = categories.get(item.pop("category_code"))
            _, was_created = Product.objects.update_or_create(
                organization=organization,
                sku=item["sku"],
                defaults={
                    "name": item["name"],
                    "barcode": item["barcode"],
                    "category": cat,
                    "unit_of_measure": item["unit_of_measure"],
                    "unit_cost": item["unit_cost"],
                    "selling_price": item["selling_price"],
                    "reorder_level": item["reorder_level"],
                },
            )
            if was_created:
                created += 1
            else:
                updated += 1

    return {"created": created, "updated": updated, "errors": []}
