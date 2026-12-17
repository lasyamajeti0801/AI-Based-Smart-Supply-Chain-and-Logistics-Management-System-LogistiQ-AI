"""Monorepo structure verification utility for LogistiQ AI."""

from pathlib import Path

REQUIRED_DIRECTORIES = [
    "frontend",
    "backend",
    "ml",
    "datasets",
    "docs",
    "scripts",
    "infrastructure",
    ".github",
]

REQUIRED_ROOT_FILES = [
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "pyproject.toml",
    "DEVELOPMENT_TRACKER.md",
    "development_progress.csv",
    ".github/PULL_REQUEST_TEMPLATE.md",
]


def verify_monorepo(root: Path | None = None) -> list[str]:
    """Return a list of missing required directories or root files."""
    base = root or Path(__file__).resolve().parent.parent
    missing: list[str] = []
    for rel_dir in REQUIRED_DIRECTORIES:
        if not (base / rel_dir).is_dir():
            missing.append(f"dir:{rel_dir}")
    for rel_file in REQUIRED_ROOT_FILES:
        if not (base / rel_file).is_file():
            missing.append(f"file:{rel_file}")
    return missing


if __name__ == "__main__":
    gaps = verify_monorepo()
    if gaps:
        raise SystemExit(f"Missing monorepo entries: {gaps}")
    print("Monorepo structure verified successfully.")
