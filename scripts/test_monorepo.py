"""Tests for monorepo architecture verification."""

from pathlib import Path

from scripts.verify_monorepo import verify_monorepo


def test_monorepo_structure_complete() -> None:
    root = Path(__file__).resolve().parent.parent
    missing = verify_monorepo(root)
    assert missing == [], f"Unexpected missing monorepo entries: {missing}"
