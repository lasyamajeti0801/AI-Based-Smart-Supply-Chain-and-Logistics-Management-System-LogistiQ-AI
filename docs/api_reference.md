# LogistiQ AI — REST & WebSocket API Reference

Interactive OpenAPI 3.0 Swagger UI is served at `/api/docs/` and raw schema at `/api/schema/`.

## Endpoint Groups

| Prefix | Domain | Key Capabilities |
|---|---|---|
| `/api/auth/` | Authentication & RBAC | `register/`, `login/`, `logout/`, `token/refresh/`, `password-reset/`, `permissions/`, `users/` |
| `/api/organizations/` | Multi-Tenant Control | Organization CRUD & configurable settings |
| `/api/dashboards/` | Role Dashboards | 8 role endpoints (`super-admin/`, `org-admin/`, `warehouse/`, `inventory/`, `supplier/`, `customer/`, `delivery/`, `analyst/`) |
| `/api/suppliers/` | Supplier Ops & Risk AI | Suppliers, Contracts, Scorecards, `/risk-analysis/` (Random Forest + Isolation Forest + SHAP) |
| `/api/products/` | Catalog & Barcodes | Categories, Products, EAN-13 SVG generation, CSV/XLSX bulk import & export |
| `/api/inventory/` | Stock Ledger | Balances, Stock In/Out, Transfers, Adjustments, Low-Stock Alerts |
| `/api/warehouses/` | Facility Ops | Warehouses, Storage Locations, Bin Allocations, Picking/Packing workflows, Utilization |
| `/api/procurement/` | Purchasing | Purchase Orders, Approval workflow, Goods Receipts, 3-Way Invoice Matching |
| `/api/orders/` | Sales & Returns | Customers, Sales Orders, Stock Reservation, Returns & Refund Records |
| `/api/deliveries/` | Dispatch & Routing | Scheduling, Agent Assignment, POD capture, `/optimize-route/` (2-opt, GA, OR-Tools) |
| `/api/fleet/` | Fleet & Maintenance | Vehicles, Drivers, Maintenance lifecycle, Fuel TCO analytics, `/predictive-maintenance/` |
| `/api/shipments/` | Tracking & Telemetry | Shipments, `/record-event/`, `/eta-prediction/`, WebSocket `/ws/shipments/<tracking_number>/` |
| `/api/notifications/` | Alerts & Celery | Notification Center, Preferences, `/dispatch/`, scheduled Beat scanners |
| `/api/analytics/` | BI & AI Suites | `/forecasting/run/`, `/stock-optimization/`, `/overview/`, `/financials/`, `/export-report/`, `/recommendations/` |
| `/api/audit/` | Security Audit | Immutable read-only `AuditLog` explorer (`audit:read`) |
