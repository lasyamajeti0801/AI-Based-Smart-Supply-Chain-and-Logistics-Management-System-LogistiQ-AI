# LogistiQ AI — Development Setup Guide

## Prerequisites
- Python 3.12+
- Node.js 22+ & npm
- PostgreSQL 16+ & Redis 7+ (or Docker Compose)

## Local Setup (Without Docker)
1. Copy `.env.example` to `.env` and adjust credentials if needed.
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .\.venv\Scripts\activate
   pip install -r backend/requirements-dev.txt
   ```
3. Run database migrations and start the Django server:
   ```bash
   cd backend
   python manage.py migrate
   python manage.py runserver
   ```
4. Install frontend dependencies and start Vite:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Docker Compose Setup
```bash
docker compose up --build
```
Services exposed:
- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000/api/`
- Swagger OpenAPI Docs: `http://localhost:8000/api/docs/`

## Running Tests & Linters
- Backend & ML tests: `pytest`
- Python linter: `ruff check .`
- Frontend lint/test/build: `cd frontend && npm run lint && npm run test && npm run build`
