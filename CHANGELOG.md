# Changelog

All notable changes to **LogistiQ AI** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-17
### Added
- **Modules 1–3 (Core Platform, Auth & 8 Role Dashboards)**: Multi-tenant PostgreSQL/Redis Django REST + JWT backend, React 19 + TypeScript + Tailwind SPA, 8 role-based dashboards (`Super Admin`, `Org Admin`, `Warehouse Manager`, `Inventory Manager`, `Supplier`, `Delivery Agent`, `Customer`, `Supply Chain Analyst`).
- **Modules 4–9 (Supply Chain ERP)**: Supplier management (contracts, scorecards), Product & EAN-13 SKU/Barcode management (CSV/XLSX bulk import/export), Inventory ledger movements & low-stock alerts, Warehouse capacity/bin/picking workflows, Purchase Orders with 3-way invoice matching, Sales Orders with stock reservation, returns & refunds.
- **Modules 10–15 (AI/ML Intelligence)**: Multi-model Demand Forecasting (Statistical, XGBoost, LSTM with chronological split), Intelligent Stock Optimization (EOQ, Safety Stock, Dynamic ROP, Stockout/Overstock Risk), Dispatch & Route Optimization (Haversine, 2-opt, Genetic Algorithm, Google OR-Tools CVRPTW + Leaflet UI), Fleet Management & Random Forest Predictive Maintenance, Supplier Risk Random Forest + Isolation Forest Anomaly Detection + SHAP explanations.
- **Modules 16–20 (Tracking, Alerts, BI, Security & Release)**: Django Channels WebSocket live Shipment Tracking & ETA Delay Prediction, Celery scheduled notifications + email dispatch, Centralized Business & Financial Analytics + PDF/Excel/CSV executive export + grounded AI Recommendation Assistant, Audit Logging middleware, DRF rate limiting, upload security, `bandit` zero-issue remediation, Playwright E2E + production Docker/Nginx topology, Mermaid architecture & user manuals.
