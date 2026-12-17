"""PDF, Excel (XLSX), and CSV executive supply-chain report generators."""

from __future__ import annotations

import csv
import io

from openpyxl import Workbook
from organizations.models import Organization
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from analytics.services import compute_centralized_overview, compute_financial_analytics


def _flatten_report_rows(org: Organization) -> list[tuple[str, str, str]]:
    overview = compute_centralized_overview(org)
    fin = compute_financial_analytics(org)
    exp = fin["expenditure_breakdown"]

    rows: list[tuple[str, str, str]] = [
        ("Financials", "Gross Revenue ($)", f"{fin['gross_revenue']:.2f}"),
        ("Financials", "Processed Refunds ($)", f"{fin['refunds']:.2f}"),
        ("Financials", "Net Revenue ($)", f"{fin['net_revenue']:.2f}"),
        ("Financials", "Cost of Goods Sold ($)", f"{fin['cogs']:.2f}"),
        ("Financials", "Procurement Spend ($)", f"{exp['procurement']:.2f}"),
        ("Financials", "Fleet Fuel Cost ($)", f"{exp['fleet_fuel']:.2f}"),
        ("Financials", "Fleet Maintenance Cost ($)", f"{exp['fleet_maintenance']:.2f}"),
        ("Financials", "Last-Mile Freight Cost ($)", f"{exp['last_mile_freight']:.2f}"),
        ("Financials", "Net Operating Margin ($)", f"{fin['net_operating_margin']:.2f}"),
        ("Orders", "Total Sales Orders", str(overview["orders"]["total"])),
        ("Orders", "Delivered Orders", str(overview["orders"]["delivered"])),
        ("Inventory", "SKU Locations", str(overview["inventory"]["sku_locations"])),
        ("Inventory", "Total Units On Hand", str(overview["inventory"]["total_units_on_hand"])),
        ("Inventory", "Low-Stock SKUs", str(overview["inventory"]["low_stock_count"])),
        ("Warehouses", "Active Facilities", str(overview["warehouses"]["active_facilities"])),
        ("Warehouses", "Utilization (%)", str(overview["warehouses"]["utilization_pct"])),
        ("Logistics", "On-Time Delivery Rate (%)", str(overview["logistics"]["on_time_delivery_rate_pct"])),
        ("Logistics", "Active Shipments", str(overview["logistics"]["active_shipments"])),
        ("Logistics", "Delayed Shipments", str(overview["logistics"]["delayed_shipments"])),
        ("Suppliers", "Active Suppliers", str(overview["suppliers"]["active_count"])),
        ("Suppliers", "Average Reliability Score", str(overview["suppliers"]["avg_reliability_score"])),
        ("Fleet", "Total Vehicles", str(overview["fleet"]["total_vehicles"])),
        ("Fleet", "Vehicles in Maintenance", str(overview["fleet"]["in_maintenance"])),
    ]
    return rows


def generate_csv_report(org: Organization) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Domain", "Metric", "Value"])
    for domain, metric, val in _flatten_report_rows(org):
        writer.writerow([domain, metric, val])
    return buf.getvalue().encode("utf-8")


def generate_excel_report(org: Organization) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Executive Summary"
    ws.append(["Organization", org.name])
    ws.append(["Domain", "Metric", "Value"])
    for domain, metric, val in _flatten_report_rows(org):
        ws.append([domain, metric, val])

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def generate_pdf_report(org: Organization) -> bytes:
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    y = height - 50

    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(48, y, f"LogistiQ AI — Supply Chain & Financial Report ({org.name})")
    y -= 24

    pdf.setFont("Helvetica", 10)
    for domain, metric, val in _flatten_report_rows(org):
        if y < 55:
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 10)
        pdf.drawString(48, y, f"[{domain}] {metric}")
        pdf.drawRightString(width - 48, y, val)
        y -= 16

    pdf.save()
    return buf.getvalue()
