# Contributing to LogistiQ AI

1. Synchronize `main` (`git pull --ff-only origin main`) before creating a feature branch (`feature/<task-id>-slug`, `fix/...`, `security/...`, `test/...`, `docs/...`).
2. Follow Conventional Commits (`feat(...)`, `fix(...)`, `security(...)`, `test(...)`, `docs(...)`).
3. Ensure backend linting and tests pass (`ruff check .`, `bandit -r backend ml`, `pytest`) and frontend checks pass (`npm run lint && npm run test && npm run build`).
4. Never commit `.env` secrets, virtual environments, `node_modules/`, or large trained model binaries.
