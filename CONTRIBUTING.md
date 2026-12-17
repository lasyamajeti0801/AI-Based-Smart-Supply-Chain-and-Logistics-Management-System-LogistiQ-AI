# Contributing to LogistiQ AI

Thank you for contributing to **LogistiQ AI — AI-Based Smart Supply Chain and Logistics Management System**.

## Branching Strategy
- Always branch off the latest `main` branch.
- Use descriptive prefixes: `feature/`, `fix/`, `test/`, `docs/`, `security/`, `refactor/`.
- Example: `feature/048-xgboost-forecasting`.

## Commit Message Convention
Follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat(scope): description`
- `fix(scope): description`
- `test(scope): description`
- `docs(scope): description`
- `ci(scope): description`
- `security(scope): description`

## Pull Request Process
1. Ensure tests, linters (`ruff`, `eslint`), and type checks (`tsc`) pass locally.
2. Fill out all sections of `.github/PULL_REQUEST_TEMPLATE.md`.
3. Never commit `.env` files, credentials, `node_modules/`, `.venv/`, or large generated ML artifacts.
4. Keep changes scoped to a single task from `DEVELOPMENT_TRACKER.md`.
