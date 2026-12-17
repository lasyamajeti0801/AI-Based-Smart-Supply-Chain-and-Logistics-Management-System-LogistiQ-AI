# Security Policy — LogistiQ AI

## Supported Versions
LogistiQ AI follows an enterprise security lifecycle on `main`.

## Security Controls Implemented
- **Authentication & Sessions**: JWT short-lived access tokens (`30m`) with rotating refresh tokens (`7d`) and token blacklisting on logout. Password hashing uses Django PBKDF2/Argon2.
- **Authorization & Multi-Tenancy**: Backend capability matrix (`accounts/permissions.py`), `TenantScopedMixin`, and `TenantHeaderPermission` prevent cross-organization data access.
- **Rate Limiting & Validation**: DRF scoped/user/anon throttles (`429 Too Many Requests`), active-markup stripping, identifier validation, and CSV formula injection protection.
- **Upload Security**: Extension whitelisting, traversal sanitization, executable binary blocking (`MZ`/`ELF`), and magic-byte verification (`%PDF`, `PK`).
- **Headers & Auditing**: `SecurityHeadersMiddleware` injects CSP, `X-Frame-Options: DENY`, `Referrer-Policy`, `X-Content-Type-Options: nosniff`, and `Permissions-Policy`. Sensitive mutations are logged in `AuditLog`.
- **Static & Dependency Scanning**: Run `bandit -r backend ml` and `npm audit` before releases.

## Secret Management
Never commit `.env` files, database passwords, JWT keys, or cloud credentials. Configure all secrets via environment variables documented in `.env.example`.

## Reporting a Vulnerability
Please report suspected vulnerabilities privately via GitHub Security Advisories for this repository.
