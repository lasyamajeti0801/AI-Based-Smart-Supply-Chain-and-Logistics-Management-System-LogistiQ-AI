"""Secure file upload validation preventing unsafe extensions, path traversal, and bombs."""

from __future__ import annotations

import os
from pathlib import Path

from rest_framework.exceptions import ValidationError

DEFAULT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_TABULAR_EXTENSIONS = {".csv", ".xlsx"}
ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".csv", ".xlsx"}


def validate_uploaded_file(
    uploaded_file,
    *,
    allowed_extensions: set[str] | None = None,
    max_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
) -> str:
    """Validate uploaded file name, extension, byte size, and magic header."""
    if uploaded_file is None:
        raise ValidationError({"file": "No file was provided."})

    raw_name = str(getattr(uploaded_file, "name", "")).strip()
    if not raw_name or "\x00" in raw_name or "/" in raw_name or "\\" in raw_name or ".." in raw_name:
        raise ValidationError({"file": "Unsafe filename or path traversal sequence detected."})

    ext = Path(raw_name).suffix.lower()
    allowed = allowed_extensions or ALLOWED_DOCUMENT_EXTENSIONS
    if ext not in allowed:
        raise ValidationError(
            {"file": f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(allowed))}."}
        )

    size = int(getattr(uploaded_file, "size", 0) or 0)
    if size <= 0:
        raise ValidationError({"file": "Uploaded file cannot be empty."})
    if size > max_bytes:
        raise ValidationError({"file": f"Uploaded file exceeds {max_bytes // (1024 * 1024)} MB limit."})

    # Inspect leading magic bytes for PDF/XLSX/executable signatures
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else None
    header = uploaded_file.read(8) if hasattr(uploaded_file, "read") else b""
    if pos is not None and hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    if header.startswith(b"MZ") or header.startswith(b"\x7fELF"):
        raise ValidationError({"file": "Executable binary content is strictly prohibited."})
    if ext == ".pdf" and not header.startswith(b"%PDF"):
        raise ValidationError({"file": "Invalid PDF signature."})
    if ext == ".xlsx" and not header.startswith(b"PK"):
        raise ValidationError({"file": "Invalid XLSX archive signature."})

    return os.path.basename(raw_name)
