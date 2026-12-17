# LogistiQ AI — System Architecture & ER Diagrams

## 1. High-Level System Architecture

```mermaid
flowchart LR
    Client["React 19 + TypeScript + Vite SPA"] -->|REST / JWT| Nginx["Nginx Reverse Proxy"]
    Client -->|WebSocket /ws/shipments/| Nginx
    Nginx --> API["Django 5.2 + DRF + Daphne ASGI"]
    API --> PG["PostgreSQL Database"]
    API --> Redis["Redis Broker & Channels"]
    API --> ML["ML Engine (XGBoost, LSTM, OR-Tools, RF, SHAP)"]
    Redis --> Worker["Celery Worker & Beat"]
    Worker --> PG
```

## 2. Core Multi-Organization Entity-Relationship Diagram

```mermaid
erDiagram
    ORGANIZATION ||--o{ USER : employs
    ORGANIZATION ||--o{ SUPPLIER : contracts
    ORGANIZATION ||--o{ PRODUCT : catalogs
    ORGANIZATION ||--o{ WAREHOUSE : operates
    ORGANIZATION ||--o{ INVENTORY_ITEM : tracks
    ORGANIZATION ||--o{ PURCHASE_ORDER : issues
    ORGANIZATION ||--o{ SALES_ORDER : fulfills
    ORGANIZATION ||--o{ DELIVERY : dispatches
    ORGANIZATION ||--o{ VEHICLE : owns
    ORGANIZATION ||--o{ SHIPMENT : monitors
    ORGANIZATION ||--o{ AUDIT_LOG : records
```

## 3. JWT & Multi-Tenant Authentication Flow

```mermaid
sequenceDiagram
    participant U as User (SPA)
    participant API as Django Auth (/api/auth/login/)
    participant DB as PostgreSQL
    U->>API: POST email + password
    API->>DB: Verify hash & Organization membership
    API-->>U: Access JWT (30m) + Rotating Refresh JWT (7d)
    U->>API: Authorized API request + Bearer Token
    API->>API: TenantHeaderPermission + HasRolePermission
    API-->>U: Organization-scoped JSON response
```

## 4. AI/ML & Logistics Pipelines

```mermaid
flowchart TD
    Sales["Historical Sales / Orders"] --> Prep["Sales Pipeline (leakage-free split)"]
    Prep --> Models["Statistical / XGBoost / LSTM"]
    Models --> Opt["EOQ, Safety Stock, Dynamic ROP & Risk"]
    Suppliers["Supplier Scorecards & Invoices"] --> RF["Random Forest + Isolation Forest + SHAP"]
    Deliveries["Waypoints + Capacity + Time Windows"] --> VRP["Shortest-Path vs GA vs OR-Tools CVRPTW"]
```
