# Security Policy

## Reporting a Vulnerability
If you discover a security vulnerability in LogistiQ AI, please report it responsibly to the project maintainers rather than opening a public issue.

## Security Standards
- Passwords must be hashed using Django's PBKDF2/Argon2 password hashers.
- All tenant-scoped API endpoints enforce strict organization-level isolation and RBAC checks on the backend.
- Secrets, tokens, database passwords, and private datasets must never be committed to version control.
- Use `.env.example` as a template for local configuration.
