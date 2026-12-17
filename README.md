# LogistiQ AI — AI-Based Smart Supply Chain and Logistics Management System

LogistiQ AI is an enterprise-grade, multi-organization supply chain and logistics management platform combining Django REST Framework, React TypeScript, PostgreSQL, Redis, Celery, Channels, and Machine Learning pipelines.

## Architecture Overview

```mermaid
flowchart LR
    UI["React + TypeScript + Vite"] -->|REST / JWT / WS| API["Django REST Framework + Channels"]
    API --> PG["PostgreSQL"]
    API --> RD["Redis Cache & Broker"]
    RD --> CW["Celery Workers"]
    API --> ML["ML Pipelines (XGBoost, LSTM, OR-Tools, RF, SHAP)"]
```

## Core Capabilities
- **Multi-Tenant RBAC**: 8 role-based dashboards with strict backend organization isolation.
- **Operations**: Suppliers, Product Catalog, Inventory Control, Warehouses, Procurement, Sales Orders, Fleet & Delivery Management, and WebSocket Shipment Tracking.
- **AI / ML**: Demand Forecasting (Statistical, XGBoost, LSTM), EOQ/Safety Stock/ROP Optimization, Route Optimization (Shortest Path, Genetic Algorithm, OR-Tools), Supplier Risk + SHAP, and Predictive Maintenance.

## Quick Start
See [Development Setup Guide](docs/development_setup.md) or launch the stack with:
```bash
# Development
docker compose up --build

# Production
docker compose -f docker-compose.prod.yml up --build -d
```

## Documentation & Tracking
- [System Architecture & ER Diagrams](docs/architecture.md)
- [REST & WebSocket API Reference](docs/api_reference.md)
- [User Manual & Roles Guide](docs/user_manual.md)
- [Development Progress Tracker](DEVELOPMENT_TRACKER.md)
- [Release Changelog](CHANGELOG.md)
- [Contributing Guidelines](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
