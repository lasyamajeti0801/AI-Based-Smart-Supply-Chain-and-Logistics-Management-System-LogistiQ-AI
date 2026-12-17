# LogistiQ AI — User Manual & Operations Guide

## User Roles & Responsibilities

1. **Super Admin**: Platform-wide organization governance, billing plan visibility, cross-tenant administration.
2. **Organization Admin**: Full tenant operations, user onboarding, procurement approvals, fleet/warehouse oversight, and audit review.
3. **Warehouse Manager**: Storage capacity management, bin/shelf allocation, picking/packing tasks, delivery dispatch.
4. **Inventory Manager**: SKU catalog management, stock transfers/adjustments, AI Demand Forecasting, Stock Optimization (EOQ/ROP).
5. **Supplier**: Purchase order visibility, compliance contracts, scorecard monitoring.
6. **Delivery Agent**: Assigned delivery execution, route navigation, Proof of Delivery capture, live checkpoint events.
7. **Customer**: Sales order tracking, return requests, live shipment tracking.
8. **Supply Chain Analyst**: Cross-domain BI dashboards, Supplier Risk SHAP insights, Executive Command reports (`PDF`/`XLSX`/`CSV`), AI Recommendation Assistant.

## Dataset Ingestion Guidelines
- Historical sales datasets uploaded to `/api/analytics/forecasting/run/` accept `.csv` / `.xlsx` with columns `date`, `sku`, `quantity_sold`.
- Product bulk imports accept CSV/XLSX via `/api/products/import-export/`.
- Synthetic bootstrap priors used when tenant maintenance/default history has fewer than 25 labeled rows are always disclosed explicitly in API responses (`model_basis` and `limitations`).

## Known Limitations & Future Enhancements
- When Python 3.13 runs without a TensorFlow wheel, the LSTM forecaster transparently uses its NumPy BPTT LSTM backend; Python 3.12 production Docker containers support full `tensorflow` runtime if added to requirements.
- Future enhancements include live telematics OBD-II MQTT ingestion, automated ERP EDI 850/856 connectors, and multi-depot dynamic re-routing triggers.
