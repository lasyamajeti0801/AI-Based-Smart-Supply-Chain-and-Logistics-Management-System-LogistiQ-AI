"""Centralized input validation and sanitization helpers for enterprise security."""

from __future__ import annotations

import re

from rest_framework.exceptions import ValidationError

SCRIPT_TAG_RE = re.compile(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL)
HTML_EVENT_RE = re.compile(r"\bon\w+\s*=", re.IGNORECASE)
SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")


def sanitize_text_input(value: str, *, field_name: str = "input", max_length: int = 2000) -> str:
    """Reject dangerous active markup and enforce maximum field bounds."""
    cleaned = value.strip()
    if len(cleaned) > max_length:
        raise ValidationError({field_name: f"Exceeds maximum allowed length of {max_length} characters."})
    if SCRIPT_TAG_RE.search(cleaned) or HTML_EVENT_RE.search(cleaned):
        raise ValidationError({field_name: "Unsafe HTML/script content is not allowed."})
    return cleaned


def validate_safe_identifier(value: str, *, field_name: str = "code") -> str:
    """Ensure codes/SKUs/tracking IDs use safe alphanumeric characters without path traversal."""
    cleaned = value.strip()
    if not SAFE_IDENTIFIER_RE.match(cleaned):
        raise ValidationError(
            {field_name: "Must contain only alphanumeric characters, dots, underscores, or hyphens (max 64)."}
        )
    return cleaned


def sanitize_csv_cell(value: str) -> str:
    """Mitigate spreadsheet formula injection when exporting user-supplied fields to CSV/Excel."""
    if value and value[0] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + value
    return value
